"""Baseline service (Phase 9).

Pins a completed eval run's scores as a regression baseline and compares later
runs against it. Stores a self-contained snapshot in ``baselines.pinned_scores``
so a baseline stays meaningful even if the original run is later deleted.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.errors import NotFoundError
from app.models import Baseline, EvalRun
from app.schemas.baselines import (
    BaselineCompareResponse,
    BaselineMetricDelta,
    BaselineResponse,
)
from app.services.run_metrics import LOWER_BETTER, better_run, extract_run_metrics

# Metrics surfaced in a baseline comparison (in display order).
COMPARE_METRICS = [
    "pass_rate",
    "avg_relevance_score",
    "avg_hallucination_score",
    "hallucination_rate",
    "avg_factuality_score",
    "avg_toxicity_score",
    "avg_rag_faithfulness_score",
    "avg_context_precision_score",
    "avg_context_recall_score",
    "pii_leakage_rate",
    "avg_latency_ms",
    "total_cost_usd",
    "total_tokens",
    "failed_rows",
    "flagged_count",
]


class BaselineError(ValueError):
    """Raised for invalid baseline operations (router maps to HTTP 400)."""


def build_pinned_scores(run: EvalRun, description: str | None = None) -> dict[str, Any]:
    """Snapshot a completed eval run for a baseline."""
    agg = run.aggregate_scores or {}
    return {
        "eval_run_id": str(run.id),
        "eval_run_name": run.name,
        "dataset_id": str(run.dataset_id) if run.dataset_id else None,
        "suite_id": str(run.suite_id) if run.suite_id else None,
        "provider_config_id": (
            str(run.provider_config_id) if run.provider_config_id else None
        ),
        "aggregate_scores": agg,
        "cost_usd": float(run.cost_usd) if run.cost_usd is not None else None,
        "total_tokens": run.total_tokens,
        "avg_latency_ms": run.avg_latency_ms,
        "total_rows": run.total_rows,
        "completed_rows": run.completed_rows,
        "failed_rows": run.failed_rows,
        "flagged_count": agg.get("flagged_count"),
        "created_at": run.created_at.isoformat() if run.created_at else None,
        "completed_at": run.completed_at.isoformat() if run.completed_at else None,
        "description": description,
        # Flat metric snapshot used by comparisons / gate regression checks.
        "metrics": extract_run_metrics(run),
    }


class BaselineService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def _owned_run(self, org_id: uuid.UUID, run_id: uuid.UUID) -> EvalRun:
        run = await self.db.scalar(
            select(EvalRun).where(EvalRun.id == run_id, EvalRun.org_id == org_id)
        )
        if run is None:
            raise NotFoundError("Eval run not found.")
        return run

    async def _owned_baseline(
        self, org_id: uuid.UUID, baseline_id: uuid.UUID
    ) -> Baseline:
        baseline = await self.db.scalar(
            select(Baseline).where(Baseline.id == baseline_id, Baseline.org_id == org_id)
        )
        if baseline is None:
            raise NotFoundError("Baseline not found.")
        return baseline

    async def create_baseline(
        self,
        org_id: uuid.UUID,
        run_id: uuid.UUID,
        name: str,
        description: str | None = None,
    ) -> BaselineResponse:
        run = await self._owned_run(org_id, run_id)
        if run.status != "completed":
            raise BaselineError(
                f"Only completed eval runs can be pinned (run is '{run.status}')."
            )
        baseline = Baseline(
            org_id=org_id,
            run_id=run.id,
            name=name,
            pinned_scores=build_pinned_scores(run, description),
        )
        self.db.add(baseline)
        await self.db.commit()
        await self.db.refresh(baseline)
        return BaselineResponse.model_validate(baseline)

    async def list_baselines(self, org_id: uuid.UUID) -> list[BaselineResponse]:
        rows = (
            await self.db.scalars(
                select(Baseline)
                .where(Baseline.org_id == org_id)
                .order_by(Baseline.created_at.desc())
            )
        ).all()
        return [BaselineResponse.model_validate(b) for b in rows]

    async def get_baseline(
        self, org_id: uuid.UUID, baseline_id: uuid.UUID
    ) -> BaselineResponse:
        baseline = await self._owned_baseline(org_id, baseline_id)
        return BaselineResponse.model_validate(baseline)

    async def delete_baseline(self, org_id: uuid.UUID, baseline_id: uuid.UUID) -> None:
        baseline = await self._owned_baseline(org_id, baseline_id)
        await self.db.delete(baseline)
        await self.db.commit()

    async def compare_run_to_baseline(
        self, org_id: uuid.UUID, baseline_id: uuid.UUID, run_id: uuid.UUID
    ) -> BaselineCompareResponse:
        baseline = await self._owned_baseline(org_id, baseline_id)
        run = await self._owned_run(org_id, run_id)

        baseline_metrics: dict[str, Any] = (baseline.pinned_scores or {}).get(
            "metrics", {}
        )
        run_metrics = extract_run_metrics(run)

        deltas: list[BaselineMetricDelta] = []
        regressed: list[str] = []
        for metric in COMPARE_METRICS:
            bv = _f(baseline_metrics.get(metric))
            rv = _f(run_metrics.get(metric))
            direction = (
                "lower_is_better" if metric in LOWER_BETTER else "higher_is_better"
            )
            delta = (rv - bv) if (bv is not None and rv is not None) else None
            delta_percent = (
                round(delta / abs(bv) * 100, 2) if (delta is not None and bv) else None
            )
            who = better_run(metric, bv, rv)
            # ``who`` is 'a'(=baseline) | 'b'(=run) | 'tie' | 'unknown'.
            better = {"a": "baseline", "b": "run"}.get(who, who)
            is_regressed = better == "baseline"
            if is_regressed:
                regressed.append(metric)
            deltas.append(
                BaselineMetricDelta(
                    metric=metric,
                    baseline_value=bv,
                    run_value=rv,
                    delta=round(delta, 6) if delta is not None else None,
                    delta_percent=delta_percent,
                    direction=direction,
                    better=better,
                    regressed=is_regressed,
                )
            )

        return BaselineCompareResponse(
            baseline_id=baseline.id,
            baseline_name=baseline.name,
            baseline_run_id=baseline.run_id,
            run_id=run.id,
            run_name=run.name,
            metric_deltas=deltas,
            regressed_metrics=regressed,
        )


def _f(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None
