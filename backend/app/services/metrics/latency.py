"""Latency metric — wall-clock time of the completion."""

from __future__ import annotations

from typing import Any

from app.services.llm_client import LLMCompletionResult
from app.services.metrics.base import Metric, MetricScore

DEFAULT_LATENCY_MS_MAX = 10_000


class LatencyMetric(Metric):
    name = "latency"

    async def score(
        self,
        row: dict[str, Any],
        completion: LLMCompletionResult,
        config: dict[str, Any],
    ) -> MetricScore:
        threshold = config.get("latency_ms_max", DEFAULT_LATENCY_MS_MAX)
        latency = completion.latency_ms
        passed = latency <= threshold
        return MetricScore(
            score=float(latency),
            passed=passed,
            reason=(
                f"Latency {latency} ms "
                f"{'within' if passed else 'exceeds'} threshold {threshold} ms."
            ),
            metadata={"latency_ms": latency, "threshold_ms": threshold},
        )
