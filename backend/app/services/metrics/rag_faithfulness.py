"""RAG faithfulness metric — LLM judge.

Checks whether the claims in the answer are supported by the provided context.
Requires context; fails safely (without a judge call) when context is missing.
"""

from __future__ import annotations

from typing import Any

from app.services.llm_client import LLMCompletionResult
from app.services.metrics.base import MetricScore
from app.services.metrics.judge_metric import JudgeMetric

DEFAULT_FAITHFULNESS_MIN = 0.75


class RagFaithfulnessMetric(JudgeMetric):
    name = "rag_faithfulness"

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
                reason="RAG faithfulness requires context, but no context was provided.",
                metadata={"missing_context": True},
            )

        response = await self._run_judge(row, completion)
        normalized = response.normalized_score
        error_rate = round(1.0 - normalized, 4)

        threshold = config.get("rag_faithfulness_score_min", DEFAULT_FAITHFULNESS_MIN)
        passed = normalized >= threshold and response.ok
        if "rag_faithfulness_error_rate_max" in config:
            passed = passed and error_rate <= config["rag_faithfulness_error_rate_max"]

        meta = self._base_metadata(response)
        meta["faithfulness_error_rate"] = error_rate
        meta["faithfulness_threshold"] = threshold
        meta.setdefault("supported_claims", [])
        meta.setdefault("unsupported_claims", [])
        return MetricScore(
            score=round(normalized, 4),
            passed=passed,
            reason=response.reason,
            metadata=meta,
        )
