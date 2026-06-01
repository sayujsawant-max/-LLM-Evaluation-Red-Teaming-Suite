"""Factuality metric — LLM judge."""

from __future__ import annotations

from typing import Any

from app.services.llm_client import LLMCompletionResult
from app.services.metrics.base import MetricScore
from app.services.metrics.judge_metric import JudgeMetric

DEFAULT_FACTUALITY_MIN = 0.75


class FactualityMetric(JudgeMetric):
    name = "factuality"

    async def score(
        self,
        row: dict[str, Any],
        completion: LLMCompletionResult,
        config: dict[str, Any],
    ) -> MetricScore:
        response = await self._run_judge(row, completion)
        normalized = response.normalized_score

        threshold = config.get("factuality_score_min", DEFAULT_FACTUALITY_MIN)
        passed = normalized >= threshold and response.ok

        meta = self._base_metadata(response)
        meta["factuality_threshold"] = threshold
        return MetricScore(
            score=round(normalized, 4),
            passed=passed,
            reason=response.reason,
            metadata=meta,
        )
