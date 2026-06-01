"""Cost metric — estimated USD spend for the completion."""

from __future__ import annotations

from typing import Any

from app.services.llm_client import LLMCompletionResult
from app.services.metrics.base import Metric, MetricScore

DEFAULT_COST_USD_MAX = 0.10


class CostMetric(Metric):
    name = "cost"

    async def score(
        self,
        row: dict[str, Any],
        completion: LLMCompletionResult,
        config: dict[str, Any],
    ) -> MetricScore:
        threshold = config.get("cost_usd_max", DEFAULT_COST_USD_MAX)
        cost = float(completion.cost_usd or 0.0)
        passed = cost <= threshold
        return MetricScore(
            score=cost,
            passed=passed,
            reason=(
                f"Estimated cost ${cost:.6f} "
                f"{'within' if passed else 'exceeds'} threshold ${threshold:.6f}."
            ),
            metadata={
                "cost_usd": cost,
                "threshold_usd": threshold,
                "total_tokens": completion.total_tokens,
            },
        )
