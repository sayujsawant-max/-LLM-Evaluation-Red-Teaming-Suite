"""Prometheus metrics for eval/judge activity.

``prometheus_client`` is an optional dependency: when it is not installed every
helper here is a no-op and ``/metrics`` returns an empty body, so the app and
test suite never require it. When present, the eval engine and judge record
completion counts and latency, and ``GET /metrics`` exposes them for scraping.
"""

from __future__ import annotations

try:
    from prometheus_client import (
        CONTENT_TYPE_LATEST,
        Counter,
        Histogram,
        generate_latest,
    )

    _ENABLED = True
except ImportError:  # pragma: no cover - exercised only when dep is absent
    _ENABLED = False
    CONTENT_TYPE_LATEST = "text/plain; charset=utf-8"

if _ENABLED:
    EVAL_COMPLETIONS = Counter(
        "evalforge_eval_completions_total",
        "LLM eval completions processed.",
        ["provider", "status"],
    )
    EVAL_LATENCY = Histogram(
        "evalforge_eval_latency_seconds",
        "Latency of LLM eval completions (seconds).",
        ["provider"],
    )
    JUDGE_CALLS = Counter(
        "evalforge_judge_calls_total",
        "LLM-as-judge calls performed.",
        ["status"],
    )


def metrics_enabled() -> bool:
    return _ENABLED


def record_eval_completion(provider: str, ok: bool, latency_ms: int | None) -> None:
    if not _ENABLED:
        return
    name = provider or "unknown"
    EVAL_COMPLETIONS.labels(provider=name, status="ok" if ok else "error").inc()
    if latency_ms is not None:
        EVAL_LATENCY.labels(provider=name).observe(latency_ms / 1000.0)


def record_judge_call(ok: bool) -> None:
    if not _ENABLED:
        return
    JUDGE_CALLS.labels(status="ok" if ok else "error").inc()


def render_metrics() -> bytes:
    """Return the Prometheus exposition payload (empty bytes if disabled)."""
    if not _ENABLED:
        return b""
    return generate_latest()
