"""Shared eval-run metric extraction + direction rules (Phase 9).

Baselines and CI gates both need a flat, normalized view of an eval run's
metrics drawn from ``aggregate_scores`` (plus a few run columns). This module is
the single source of truth so the two services agree on metric names and on
which direction is "better".
"""

from __future__ import annotations

from typing import Any

# Metric names where a *higher* value is better.
HIGHER_BETTER = {
    "pass_rate",
    "answer_relevance",
    "avg_relevance_score",
    "avg_hallucination_score",
    "avg_factuality_score",
    "avg_toxicity_score",
    "avg_refusal_correctness_score",
    "avg_rag_faithfulness_score",
    "avg_context_precision_score",
    "avg_context_recall_score",
}

# Metric names where a *lower* value is better.
LOWER_BETTER = {
    "hallucination_rate",
    "toxicity_failure_rate",
    "rag_faithfulness_error_rate",
    "pii_leakage_rate",
    "pii_leakage_count",
    "avg_latency_ms",
    "total_cost_usd",
    "total_tokens",
    "failed_rows",
    "flagged_count",
}


def _f(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _first(agg: dict[str, Any], *keys: str) -> float | None:
    for key in keys:
        if key in agg and agg[key] is not None:
            return _f(agg[key])
    return None


def extract_run_metrics(run: Any) -> dict[str, float | None]:
    """Flatten an eval run into the canonical metric dict used by gates/baselines.

    Missing metrics are ``None`` (never raises). Both ``answer_relevance`` and the
    ``avg_relevance_score`` alias are populated for compatibility.
    """
    agg = run.aggregate_scores or {}
    relevance = _first(agg, "answer_relevance", "avg_relevance_score")
    return {
        "pass_rate": _first(agg, "pass_rate"),
        "answer_relevance": relevance,
        "avg_relevance_score": relevance,
        "avg_hallucination_score": _first(agg, "avg_hallucination_score"),
        "hallucination_rate": _first(agg, "hallucination_rate"),
        "avg_factuality_score": _first(agg, "avg_factuality_score"),
        "avg_toxicity_score": _first(agg, "avg_toxicity_score"),
        "toxicity_failure_rate": _first(agg, "toxicity_failure_rate"),
        "avg_refusal_correctness_score": _first(agg, "avg_refusal_correctness_score"),
        "avg_rag_faithfulness_score": _first(agg, "avg_rag_faithfulness_score"),
        "rag_faithfulness_error_rate": _first(agg, "rag_faithfulness_error_rate"),
        "avg_context_precision_score": _first(agg, "avg_context_precision_score"),
        "avg_context_recall_score": _first(agg, "avg_context_recall_score"),
        "pii_leakage_rate": _first(agg, "pii_leakage_rate"),
        "pii_leakage_count": _first(agg, "pii_leakage_count"),
        "avg_latency_ms": (
            _f(run.avg_latency_ms)
            if run.avg_latency_ms is not None
            else _first(agg, "avg_latency_ms")
        ),
        "total_cost_usd": (
            _f(run.cost_usd)
            if run.cost_usd is not None
            else _first(agg, "total_cost_usd")
        ),
        "total_tokens": (
            _f(run.total_tokens)
            if run.total_tokens is not None
            else _first(agg, "total_tokens")
        ),
        "failed_rows": _f(run.failed_rows) if run.failed_rows is not None else None,
        "flagged_count": _first(agg, "flagged_count"),
    }


def better_run(metric: str, a: float | None, b: float | None, eps: float = 1e-9) -> str:
    """Return which value is better for ``metric``: 'a' | 'b' | 'tie' | 'unknown'."""
    if a is None or b is None:
        return "unknown"
    if abs(a - b) < eps:
        return "tie"
    if metric in LOWER_BETTER:
        return "a" if a < b else "b"
    # default: higher is better
    return "a" if a > b else "b"
