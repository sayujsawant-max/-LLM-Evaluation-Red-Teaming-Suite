"""Context recall metric — LLM judge.

Checks whether the provided context contains enough information to produce the
expected output (or answer the input). Requires context; fails safely (without a
judge call) when context is missing.
"""

from __future__ import annotations

from typing import Any

from app.services.llm_client import LLMCompletionResult
from app.services.metrics.base import MetricScore
from app.services.metrics.judge_metric import JudgeMetric

DEFAULT_RECALL_MIN = 0.70


class ContextRecallMetric(JudgeMetric):
    name = "context_recall"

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
                reason="Context recall requires context, but no context was provided.",
                metadata={"missing_context": True},
            )

        response = await self._run_judge(row, completion)
        normalized = response.normalized_score

        threshold = config.get("context_recall_score_min", DEFAULT_RECALL_MIN)
        passed = normalized >= threshold and response.ok

        meta = self._base_metadata(response)
        meta["context_recall_threshold"] = threshold
        meta.setdefault("covered_points", [])
        meta.setdefault("missing_points", [])
        return MetricScore(
            score=round(normalized, 4),
            passed=passed,
            reason=response.reason,
            metadata=meta,
        )
