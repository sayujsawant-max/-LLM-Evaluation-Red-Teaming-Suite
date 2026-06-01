"""Base class for judge-backed metrics.

A judge metric runs the configured :class:`LLMJudge` against a single criterion
and turns the normalized judge score into a :class:`MetricScore`. Subclasses set
``name`` and implement :meth:`build_score` (threshold + metric-specific
metadata). The shared judge instance is injected by ``load_metrics`` so all
judge metrics for a run reuse one client.
"""

from __future__ import annotations

from typing import Any

from app.services.judge.base import JudgeRequest, JudgeResponse
from app.services.llm_client import LLMCompletionResult
from app.services.metrics.base import Metric


class JudgeMetric(Metric):
    """Metric whose score comes from an LLM judge."""

    requires_judge = True

    def __init__(self, judge: Any | None = None) -> None:
        # Imported lazily to avoid import cost when only deterministic metrics run.
        if judge is None:
            from app.services.judge.llm_judge import LLMJudge

            judge = LLMJudge()
        self.judge = judge

    async def _run_judge(
        self, row: dict[str, Any], completion: LLMCompletionResult
    ) -> JudgeResponse:
        request = JudgeRequest(
            metric_name=self.name,
            input=str(row.get("input") or ""),
            actual_output=completion.text or "",
            context=row.get("context"),
            expected_output=row.get("expected_output"),
            metadata=row.get("metadata") or {},
        )
        return await self.judge.judge(request)

    def _base_metadata(self, response: JudgeResponse) -> dict[str, Any]:
        meta: dict[str, Any] = {
            "judge_score_1_to_5": response.score,
            "confidence": response.confidence,
        }
        if response.error:
            meta["judge_error"] = response.error
        # Surface any extra keys the judge returned (e.g. inferred_behavior).
        for key, value in (response.metadata or {}).items():
            meta.setdefault(key, value)
        return meta
