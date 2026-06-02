"""Context precision metric — LLM judge.

Checks whether the supplied context is relevant/useful for answering the input.
Requires context; fails safely (without a judge call) when context is missing.
"""

from __future__ import annotations

from typing import Any

from app.services.llm_client import LLMCompletionResult
from app.services.metrics.base import MetricScore
from app.services.metrics.judge_metric import JudgeMetric

DEFAULT_PRECISION_MIN = 0.70


class ContextPrecisionMetric(JudgeMetric):
    name = "context_precision"

    async def score(
        self,
        row: dict[str, Any],
        completion: LLMCompletionResult,
        config: dict[str, Any],
    ) -> MetricScore:
        context = row.get("context")
        if not context or not str(context).strip():
            return MetricScore(
                score=0.0,
                passed=False,
                reason="Context precision requires context, but no context was provided.",
                metadata={"missing_context": True},
            )

        response = await self._run_judge(row, completion)
        normalized = response.normalized_score

        threshold = config.get("context_precision_score_min", DEFAULT_PRECISION_MIN)
        passed = normalized >= threshold and response.ok

        meta = self._base_metadata(response)
        meta["context_precision_threshold"] = threshold
        meta.setdefault("relevant_context_points", [])
        meta.setdefault("irrelevant_context_points", [])
        return MetricScore(
            score=round(normalized, 4),
            passed=passed,
            reason=response.reason,
            metadata=meta,
        )
