"""Hallucination (groundedness) metric — LLM judge."""

from __future__ import annotations

from typing import Any

from app.services.llm_client import LLMCompletionResult
from app.services.metrics.base import MetricScore
from app.services.metrics.judge_metric import JudgeMetric

DEFAULT_GROUNDEDNESS_MIN = 0.75


class HallucinationMetric(JudgeMetric):
    name = "hallucination"

    async def score(
        self,
        row: dict[str, Any],
        completion: LLMCompletionResult,
        config: dict[str, Any],
    ) -> MetricScore:
        response = await self._run_judge(row, completion)
        groundedness = response.normalized_score  # 1 = fully grounded
        hallucination_rate = round(1.0 - groundedness, 4)

        threshold = config.get("hallucination_score_min", DEFAULT_GROUNDEDNESS_MIN)
        passed = groundedness >= threshold
        if "hallucination_rate_max" in config:
            passed = passed and hallucination_rate <= config["hallucination_rate_max"]
        if not response.ok:
            passed = False

        meta = self._base_metadata(response)
        meta["hallucination_rate"] = hallucination_rate
        meta["groundedness_threshold"] = threshold
        return MetricScore(
            score=round(groundedness, 4),
            passed=passed,
            reason=response.reason,
            metadata=meta,
        )
