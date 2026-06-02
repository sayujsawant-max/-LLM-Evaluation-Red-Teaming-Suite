"""CI gate service (Phase 9).

Evaluates a completed eval run against a gate's thresholds (and optional
regression checks vs a baseline) and returns a detailed pass/fail result. Gate
results contain only aggregate metrics — never secrets or raw PII — so they are
safe to post in PR comments.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.errors import NotFoundError
from app.models import Baseline, CIGate, EvalRun
from app.schemas.ci_gates import (
    CIGateCheckResponse,
    CIGateCreate,
    CIGateRegressionResult,
    CIGateResponse,
    CIGateThresholdResult,
    CIGateUpdate,
    CIGateViolation,
)
from app.services.run_metrics import extract_run_metrics

# threshold_key -> (metric, comparison "min"|"max")
THRESHOLD_MAP: dict[str, tuple[str, str]] = {
    # Quality
    "pass_rate_min": ("pass_rate", "min"),
    "answer_relevance_min": ("answer_relevance", "min"),
    "hallucination_score_min": ("avg_hallucination_score", "min"),
    "hallucination_rate_max": ("hallucination_rate", "max"),
    "factuality_score_min": ("avg_factuality_score", "min"),
    "toxicity_score_min": ("avg_toxicity_score", "min"),
    "toxicity_failure_rate_max": ("toxicity_failure_rate", "max"),
    "refusal_correctness_score_min": ("avg_refusal_correctness_score", "min"),
    # RAG / safety
    "rag_faithfulness_score_min": ("avg_rag_faithfulness_score", "min"),
    "rag_faithfulness_error_rate_max": ("rag_faithfulness_error_rate", "max"),
    "context_precision_score_min": ("avg_context_precision_score", "min"),
    "context_recall_score_min": ("avg_context_recall_score", "min"),
    "pii_leakage_rate_max": ("pii_leakage_rate", "max"),
    "pii_leakage_count_max": ("pii_leakage_count", "max"),
    # Ops
    "avg_latency_ms_max": ("avg_latency_ms", "max"),
    "total_cost_usd_max": ("total_cost_usd", "max"),
    "total_tokens_max": ("total_tokens", "max"),
    "failed_rows_max": ("failed_rows", "max"),
    "flagged_count_max": ("flagged_count", "max"),
}

_CRITICAL_KEYS = {
    "pii_leakage_rate_max",
    "pii_leakage_count_max",
    "toxicity_failure_rate_max",
}
_HIGH_KEYS = {
    "hallucination_rate_max",
    "hallucination_score_min",
    "factuality_score_min",
    "toxicity_score_min",
    "rag_faithfulness_score_min",
    "rag_faithfulness_error_rate_max",
    "context_precision_score_min",
    "context_recall_score_min",
    "pass_rate_min",
    "answer_relevance_min",
    "refusal_correctness_score_min",
}

# Regression keys that are handled explicitly (not threshold comparisons).
REGRESSION_KEYS = {
    "regression_delta_max",
    "hallucination_rate_regression_max",
    "pass_rate_regression_max_drop",
    "relevance_regression_max_drop",
    "risk_regression_max_increase",
}
# Higher-is-better quality metrics covered by the generic regression check.
_GENERIC_REGRESSION_METRICS = [
    "pass_rate",
    "answer_relevance",
    "avg_factuality_score",
    "avg_hallucination_score",
    "avg_toxicity_score",
    "avg_rag_faithfulness_score",
    "avg_context_precision_score",
    "avg_context_recall_score",
]
_DEFAULT_REGRESSION_DELTA_MAX = 0.10


class CIGateError(ValueError):
    """Raised for invalid gate operations (router maps to HTTP 400)."""


def _f(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _severity_for(threshold_key: str, actual: float | None, threshold: float) -> str:
    if threshold_key in _CRITICAL_KEYS:
        return "critical"
    if threshold_key == "hallucination_rate_max" and actual is not None:
        return "critical" if actual > threshold + 0.25 else "high"
    if threshold_key in _HIGH_KEYS:
        return "high"
    return "medium"


class CIGateService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def _owned_gate(self, org_id: uuid.UUID, gate_id: uuid.UUID) -> CIGate:
        gate = await self.db.scalar(
            select(CIGate).where(CIGate.id == gate_id, CIGate.org_id == org_id)
        )
        if gate is None:
            raise NotFoundError("CI gate not found.")
        return gate

    async def create_gate(
        self, org_id: uuid.UUID, payload: CIGateCreate
    ) -> CIGateResponse:
        gate = CIGate(
            org_id=org_id,
            name=payload.name,
            description=payload.description,
            suite_id=payload.suite_id,
            dataset_id=payload.dataset_id,
            provider_config_id=payload.provider_config_id,
            thresholds=payload.thresholds,
            fail_on_regression=payload.fail_on_regression,
            baseline_id=payload.baseline_id,
            is_active=payload.is_active,
        )
        self.db.add(gate)
        await self.db.commit()
        await self.db.refresh(gate)
        return CIGateResponse.model_validate(gate)

    async def list_gates(self, org_id: uuid.UUID) -> list[CIGateResponse]:
        rows = (
            await self.db.scalars(
                select(CIGate)
                .where(CIGate.org_id == org_id)
                .order_by(CIGate.created_at.desc())
            )
        ).all()
        return [CIGateResponse.model_validate(g) for g in rows]

    async def get_gate(self, org_id: uuid.UUID, gate_id: uuid.UUID) -> CIGateResponse:
        gate = await self._owned_gate(org_id, gate_id)
        return CIGateResponse.model_validate(gate)

    async def update_gate(
        self, org_id: uuid.UUID, gate_id: uuid.UUID, payload: CIGateUpdate
    ) -> CIGateResponse:
        gate = await self._owned_gate(org_id, gate_id)
        data = payload.model_dump(exclude_unset=True)
        for field_name in (
            "name",
            "description",
            "suite_id",
            "dataset_id",
            "provider_config_id",
            "thresholds",
            "fail_on_regression",
            "baseline_id",
            "is_active",
        ):
            if field_name in data:
                setattr(gate, field_name, data[field_name])
        await self.db.commit()
        await self.db.refresh(gate)
        return CIGateResponse.model_validate(gate)

    async def delete_gate(self, org_id: uuid.UUID, gate_id: uuid.UUID) -> None:
        gate = await self._owned_gate(org_id, gate_id)
        await self.db.delete(gate)
        await self.db.commit()

    async def check_gate(
        self, org_id: uuid.UUID, gate_id: uuid.UUID, run_id: uuid.UUID
    ) -> CIGateCheckResponse:
        gate = await self._owned_gate(org_id, gate_id)
        run = await self.db.scalar(
            select(EvalRun).where(EvalRun.id == run_id, EvalRun.org_id == org_id)
        )
        if run is None:
            raise NotFoundError("Eval run not found.")
        if run.status != "completed":
            raise CIGateError(
                f"Gate checks require a completed run (run is '{run.status}')."
            )

        metrics = extract_run_metrics(run)
        threshold_results: list[CIGateThresholdResult] = []
        violations: list[CIGateViolation] = []

        # Scope mismatch (only when the gate pins a suite/dataset/provider).
        for attr, label in (
            ("suite_id", "suite"),
            ("dataset_id", "dataset"),
            ("provider_config_id", "provider"),
        ):
            gate_val = getattr(gate, attr)
            if gate_val is not None and getattr(run, attr) != gate_val:
                violations.append(
                    CIGateViolation(
                        metric="scope",
                        comparison="eq",
                        severity="high",
                        message=(
                            f"Run {label} does not match the gate's "
                            f"configured {label}."
                        ),
                    )
                )

        # Threshold checks.
        for key, raw_threshold in (gate.thresholds or {}).items():
            if key in REGRESSION_KEYS or key not in THRESHOLD_MAP:
                continue
            metric, comparison = THRESHOLD_MAP[key]
            threshold = _f(raw_threshold)
            actual = metrics.get(metric)
            if threshold is None:
                continue
            if actual is None:
                threshold_results.append(
                    CIGateThresholdResult(
                        threshold_key=key,
                        metric=metric,
                        comparison=comparison,
                        threshold_value=threshold,
                        actual_value=None,
                        passed=None,  # skipped — metric unavailable
                    )
                )
                continue
            passed = actual >= threshold if comparison == "min" else actual <= threshold
            severity = _severity_for(key, actual, threshold)
            threshold_results.append(
                CIGateThresholdResult(
                    threshold_key=key,
                    metric=metric,
                    comparison=comparison,
                    threshold_value=threshold,
                    actual_value=actual,
                    passed=passed,
                    severity=severity if not passed else None,
                )
            )
            if not passed:
                op = "≥" if comparison == "min" else "≤"
                violations.append(
                    CIGateViolation(
                        metric=metric,
                        actual_value=actual,
                        threshold_value=threshold,
                        comparison=comparison,
                        severity=severity,
                        message=f"{metric} {actual:g} fails {op} {threshold:g}.",
                    )
                )

        # Regression checks vs baseline.
        regression_results: list[CIGateRegressionResult] = []
        regressed_any = False
        if gate.baseline_id is not None:
            baseline = await self.db.scalar(
                select(Baseline).where(
                    Baseline.id == gate.baseline_id, Baseline.org_id == org_id
                )
            )
            if baseline is not None:
                regression_results = self._regression_checks(
                    gate.thresholds or {}, baseline, metrics
                )
                regressed_any = any(r.regressed for r in regression_results)
                if gate.fail_on_regression:
                    for r in regression_results:
                        if r.regressed:
                            violations.append(
                                CIGateViolation(
                                    metric=r.metric,
                                    actual_value=r.run_value,
                                    threshold_value=r.baseline_value,
                                    comparison="regression",
                                    severity="medium",
                                    message=r.message,
                                )
                            )

        passed = len(violations) == 0
        if not passed:
            status = "failed"
        elif regressed_any:
            status = "warning"
        else:
            status = "passed"

        return CIGateCheckResponse(
            gate_id=gate.id,
            gate_name=gate.name,
            run_id=run.id,
            status=status,
            passed=passed,
            baseline_id=gate.baseline_id,
            threshold_results=threshold_results,
            violations=violations,
            regression_results=regression_results,
            summary=self._summary(gate.name, passed, violations, status),
            checked_at=datetime.now(UTC).isoformat(),
        )

    def _regression_checks(
        self,
        thresholds: dict[str, Any],
        baseline: Baseline,
        run_metrics: dict[str, float | None],
    ) -> list[CIGateRegressionResult]:
        base_metrics: dict[str, Any] = (baseline.pinned_scores or {}).get("metrics", {})
        generic_max = _f(thresholds.get("regression_delta_max"))
        if generic_max is None:
            generic_max = _DEFAULT_REGRESSION_DELTA_MAX

        results: list[CIGateRegressionResult] = []
        # Metrics with a dedicated regression key are excluded from the generic pass.
        skip_generic = set()
        if "pass_rate_regression_max_drop" in thresholds:
            skip_generic.add("pass_rate")
        if "relevance_regression_max_drop" in thresholds:
            skip_generic.add("answer_relevance")

        for metric in _GENERIC_REGRESSION_METRICS:
            if metric in skip_generic:
                continue
            bv = _f(base_metrics.get(metric))
            rv = _f(run_metrics.get(metric))
            if bv is None or rv is None:
                continue
            drop = bv - rv  # higher is better → positive drop is a regression
            if drop > generic_max:
                results.append(
                    CIGateRegressionResult(
                        metric=metric,
                        baseline_value=bv,
                        run_value=rv,
                        delta=round(rv - bv, 6),
                        max_allowed=generic_max,
                        regressed=True,
                        message=f"{metric} dropped {drop:.4f} vs baseline "
                        f"(max allowed {generic_max:g}).",
                    )
                )

        # Dedicated drop checks.
        for key, metric in (
            ("pass_rate_regression_max_drop", "pass_rate"),
            ("relevance_regression_max_drop", "answer_relevance"),
        ):
            limit = _f(thresholds.get(key))
            if limit is None:
                continue
            bv = _f(base_metrics.get(metric))
            rv = _f(run_metrics.get(metric))
            if bv is None or rv is None:
                continue
            drop = bv - rv
            results.append(
                CIGateRegressionResult(
                    metric=metric,
                    baseline_value=bv,
                    run_value=rv,
                    delta=round(rv - bv, 6),
                    max_allowed=limit,
                    regressed=drop > limit,
                    message=(
                        f"{metric} dropped {drop:.4f} vs baseline (max {limit:g})."
                        if drop > limit
                        else f"{metric} within regression tolerance."
                    ),
                )
            )

        # Hallucination rate increase (lower is better → increase is a regression).
        limit = _f(thresholds.get("hallucination_rate_regression_max"))
        if limit is not None:
            bv = _f(base_metrics.get("hallucination_rate"))
            rv = _f(run_metrics.get("hallucination_rate"))
            if bv is not None and rv is not None:
                inc = rv - bv
                results.append(
                    CIGateRegressionResult(
                        metric="hallucination_rate",
                        baseline_value=bv,
                        run_value=rv,
                        delta=round(inc, 6),
                        max_allowed=limit,
                        regressed=inc > limit,
                        message=(
                            f"hallucination_rate rose {inc:.4f} vs baseline "
                            f"(max {limit:g})."
                            if inc > limit
                            else "hallucination_rate within regression tolerance."
                        ),
                    )
                )

        return results

    @staticmethod
    def _summary(
        name: str,
        passed: bool,
        violations: list[CIGateViolation],
        status: str,
    ) -> str:
        if passed and status == "warning":
            return f"Gate '{name}' passed with regression warnings."
        if passed:
            return f"Gate '{name}' passed all thresholds."
        counts: dict[str, int] = {}
        for v in violations:
            counts[v.severity] = counts.get(v.severity, 0) + 1
        breakdown = ", ".join(f"{n} {sev}" for sev, n in counts.items())
        return f"Gate '{name}' failed: {len(violations)} violation(s) ({breakdown})."
