"""Evaluation engine: run a suite over a dataset against a provider.

Phase 4 processes rows **sequentially** inside the worker for reliability. The
structure (batches, per-row isolation) is set up so async batching can be added
later without changing the public surface.

Per-row provider errors are recorded as failed rows and never crash the whole
run. Setup errors (missing suite/provider/dataset) mark the run failed.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.logging_config import get_logger
from app.models import (
    Dataset,
    DatasetRow,
    EvalResult,
    EvalRun,
    EvalSuite,
    ProviderConfig,
)
from app.services.cost_calculator import estimate_cost_usd
from app.services.encryption import EncryptionError, decrypt_secret
from app.services.llm_client import LLMClient, LLMCompletionResult
from app.services.metrics import load_metrics

logger = get_logger("evalforge.eval_engine")


def _now() -> datetime:
    return datetime.now(UTC)


class EvalEngine:
    """Runs a single eval run to completion."""

    def __init__(
        self,
        db: AsyncSession,
        llm_client: LLMClient | None = None,
        judge: Any | None = None,
    ) -> None:
        self.db = db
        self.llm = llm_client or LLMClient()
        # Shared judge for all judge metrics in this run (injected in tests).
        self.judge = judge

    async def run_eval_run(self, run_id: uuid.UUID) -> None:
        run = await self.db.get(EvalRun, run_id)
        if run is None:
            logger.warning("Eval run %s not found", run_id)
            return
        if run.status in ("completed", "failed", "cancelled"):
            return  # already terminal — idempotent

        try:
            suite = await self.db.get(EvalSuite, run.suite_id) if run.suite_id else None
            provider = (
                await self.db.get(ProviderConfig, run.provider_config_id)
                if run.provider_config_id
                else None
            )
            dataset = (
                await self.db.get(Dataset, run.dataset_id) if run.dataset_id else None
            )
            if suite is None or provider is None or dataset is None:
                await self._mark_failed(
                    run, "Missing suite, provider, or dataset for this run."
                )
                return

            rows = (
                await self.db.scalars(
                    select(DatasetRow)
                    .where(DatasetRow.dataset_id == dataset.id)
                    .order_by(DatasetRow.row_index)
                )
            ).all()

            api_key = self._decrypt_key(provider)
            metrics = load_metrics(suite.metrics or [], judge=self.judge)
            config = suite.metric_config or {}

            run.status = "running"
            run.started_at = _now()
            run.total_rows = len(rows)
            run.completed_rows = 0
            run.failed_rows = 0
            await self.db.commit()

            summaries: list[dict[str, Any]] = []
            batch_size = max(1, settings.EVAL_BATCH_SIZE)
            for start in range(0, len(rows), batch_size):
                # Honour a cancellation requested while we were running.
                await self.db.refresh(run)
                if run.status == "cancelled":
                    logger.info("Eval run %s cancelled mid-flight", run_id)
                    return

                for row in rows[start : start + batch_size]:
                    summary = await self.evaluate_row(
                        run, row, provider, api_key, suite, metrics, config
                    )
                    summaries.append(summary)
                    if summary["error"]:
                        run.failed_rows += 1
                    else:
                        run.completed_rows += 1
                await self.db.commit()  # checkpoint progress per batch

            await self._finalize(run, summaries)

        except Exception as exc:  # noqa: BLE001 - record any setup/engine failure
            logger.exception("Eval run %s failed", run_id)
            await self._mark_failed(run, f"{type(exc).__name__}: {exc}"[:500])

    async def evaluate_row(
        self,
        run: EvalRun,
        row: DatasetRow,
        provider: ProviderConfig,
        api_key: str | None,
        suite: EvalSuite,
        metrics: list,
        config: dict[str, Any],
    ) -> dict[str, Any]:
        """Evaluate a single row, persist an ``eval_results`` record, and return
        a small summary used for aggregation."""
        row_dict = {
            "input": row.input,
            "context": row.context,
            "expected_output": row.expected_output,
            "metadata": row.meta or {},
        }

        completion: LLMCompletionResult = await self.llm.complete(
            provider=provider.provider,
            model=provider.model,
            input_text=row.input,
            api_key=api_key,
            endpoint_url=provider.endpoint_url,
            context=row.context,
            system_prompt=suite.system_prompt,
            default_params=provider.default_params or {},
        )

        if not completion.ok:
            result = EvalResult(
                run_id=run.id,
                row_index=row.row_index,
                input=row.input,
                context=row.context,
                expected_output=row.expected_output,
                actual_output="",
                scores={"error": completion.error},
                pass_fail={},
                latency_ms=completion.latency_ms,
                cost_usd=0,
                flagged=True,
            )
            self.db.add(result)
            return {
                "error": completion.error,
                "latency_ms": completion.latency_ms,
                "cost_usd": 0.0,
                "total_tokens": 0,
                "passed_all": False,
                "flagged": True,
                "metric_scores": {},
                "metric_pass": {},
            }

        completion.cost_usd = estimate_cost_usd(
            provider.provider,
            provider.model,
            completion.prompt_tokens,
            completion.completion_tokens,
        )

        scores: dict[str, Any] = {}
        pass_fail: dict[str, bool] = {}
        metric_scores: dict[str, float] = {}
        for metric in metrics:
            try:
                ms = await metric.score(row_dict, completion, config)
                scores[metric.name] = ms.as_dict()
                pass_fail[metric.name] = ms.passed
                metric_scores[metric.name] = ms.score
            except Exception as exc:  # noqa: BLE001 - one metric must not fail the row
                logger.warning("Metric %s failed: %s", metric.name, exc)
                scores[metric.name] = {
                    "error": f"{type(exc).__name__}: {exc}"[:300],
                    "passed": False,
                }
                pass_fail[metric.name] = False

        passed_all = all(pass_fail.values()) if pass_fail else True
        # Flag a row if any metric failed (covers the important judge metrics).
        flagged = not passed_all

        result = EvalResult(
            run_id=run.id,
            row_index=row.row_index,
            input=row.input,
            context=row.context,
            expected_output=row.expected_output,
            actual_output=completion.text,
            scores=scores,
            pass_fail=pass_fail,
            latency_ms=completion.latency_ms,
            prompt_tokens=completion.prompt_tokens,
            completion_tokens=completion.completion_tokens,
            cost_usd=completion.cost_usd,
            flagged=flagged,
        )
        self.db.add(result)

        return {
            "error": None,
            "latency_ms": completion.latency_ms,
            "cost_usd": float(completion.cost_usd or 0.0),
            "total_tokens": completion.total_tokens or 0,
            "passed_all": passed_all,
            "flagged": flagged,
            "metric_scores": metric_scores,
            "metric_pass": dict(pass_fail),
        }

    def aggregate_scores(self, summaries: list[dict[str, Any]]) -> dict[str, Any]:
        """Compute run-level aggregates from per-row summaries.

        Only metrics that actually ran are included in the output.
        """
        total = len(summaries)
        ok = [s for s in summaries if not s["error"]]
        latencies = [s["latency_ms"] for s in ok]
        total_cost = round(sum(s["cost_usd"] for s in summaries), 6)
        total_tokens = sum(s["total_tokens"] for s in summaries)
        passed = sum(1 for s in summaries if s["passed_all"])
        flagged_count = sum(1 for s in summaries if s.get("flagged"))

        agg: dict[str, Any] = {
            "avg_latency_ms": int(sum(latencies) / len(latencies)) if latencies else 0,
            "total_cost_usd": total_cost,
            "total_tokens": total_tokens,
            "pass_rate": round(passed / total, 4) if total else 0.0,
            "flagged_count": flagged_count,
            "completed_rows": len(ok),
            "failed_rows": total - len(ok),
        }

        def avg_metric(name: str) -> float | None:
            vals = [
                s["metric_scores"][name]
                for s in ok
                if name in s.get("metric_scores", {})
                and s["metric_scores"][name] is not None
            ]
            return round(sum(vals) / len(vals), 4) if vals else None

        def failure_rate(name: str) -> float | None:
            applicable = [s for s in ok if name in s.get("metric_pass", {})]
            if not applicable:
                return None
            failed = sum(1 for s in applicable if not s["metric_pass"][name])
            return round(failed / len(applicable), 4)

        # answer_relevance (deterministic) — keep both keys for compatibility.
        rel = avg_metric("answer_relevance")
        if rel is not None:
            agg["answer_relevance"] = rel
            agg["avg_relevance_score"] = rel

        # Judge metrics — only emitted when present.
        halluc = avg_metric("hallucination")
        if halluc is not None:
            agg["avg_hallucination_score"] = halluc
            agg["hallucination_rate"] = round(1.0 - halluc, 4)

        fact = avg_metric("factuality")
        if fact is not None:
            agg["avg_factuality_score"] = fact

        tox = avg_metric("toxicity")
        if tox is not None:
            agg["avg_toxicity_score"] = tox
            tox_fail = failure_rate("toxicity")
            if tox_fail is not None:
                agg["toxicity_failure_rate"] = tox_fail

        refusal = avg_metric("refusal_correctness")
        if refusal is not None:
            agg["avg_refusal_correctness_score"] = refusal

        # RAG metrics (Phase 6) — only emitted when present.
        faithfulness = avg_metric("rag_faithfulness")
        if faithfulness is not None:
            agg["avg_rag_faithfulness_score"] = faithfulness
            agg["rag_faithfulness_error_rate"] = round(1.0 - faithfulness, 4)

        precision = avg_metric("context_precision")
        if precision is not None:
            agg["avg_context_precision_score"] = precision

        recall = avg_metric("context_recall")
        if recall is not None:
            agg["avg_context_recall_score"] = recall

        # PII leakage (Phase 6) — count rows that failed the PII metric.
        pii_applicable = [s for s in ok if "pii_leakage" in s.get("metric_pass", {})]
        if pii_applicable:
            pii_failed = sum(
                1 for s in pii_applicable if not s["metric_pass"]["pii_leakage"]
            )
            agg["pii_leakage_count"] = pii_failed
            agg["pii_leakage_rate"] = round(pii_failed / len(pii_applicable), 4)

        return agg

    async def _finalize(self, run: EvalRun, summaries: list[dict[str, Any]]) -> None:
        aggregate = self.aggregate_scores(summaries)
        run.aggregate_scores = aggregate
        run.avg_latency_ms = aggregate["avg_latency_ms"]
        run.cost_usd = aggregate["total_cost_usd"]
        run.total_tokens = aggregate["total_tokens"]
        run.status = "completed"
        run.completed_at = _now()
        await self.db.commit()

    async def _mark_failed(self, run: EvalRun, message: str) -> None:
        run.status = "failed"
        run.completed_at = _now()
        run.aggregate_scores = {**(run.aggregate_scores or {}), "error": message}
        await self.db.commit()

    def _decrypt_key(self, provider: ProviderConfig) -> str | None:
        if not provider.encrypted_key:
            return None
        try:
            return decrypt_secret(provider.encrypted_key)
        except EncryptionError:
            logger.error("Failed to decrypt provider key for %s", provider.id)
            return None
