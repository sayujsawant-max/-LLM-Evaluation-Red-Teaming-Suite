"""Shared test double for the LLM judge (no network)."""

from __future__ import annotations

from app.services.judge.base import JudgeRequest, JudgeResponse


class FakeJudge:
    """Deterministic judge stand-in.

    ``scores`` maps metric_name -> normalized score in [0, 1]; ``default`` is used
    for unmapped metrics. When ``fail`` is True every call returns the safe
    fallback (as the real judge does on error).
    """

    def __init__(
        self,
        scores: dict[str, float] | None = None,
        default: float = 1.0,
        fail: bool = False,
        metadata: dict[str, dict] | None = None,
    ) -> None:
        self.scores = scores or {}
        self.default = default
        self.fail = fail
        # Per-metric extra metadata (e.g. supported_claims for RAG metrics).
        self.metadata = metadata or {}
        self.requests: list[JudgeRequest] = []

    async def judge(self, request: JudgeRequest) -> JudgeResponse:
        self.requests.append(request)
        if self.fail:
            return JudgeResponse(
                score=0.0,
                normalized_score=0.0,
                passed=False,
                reason="judge_error: simulated failure",
                metadata={"judge_error": "SimulatedError"},
                error="SimulatedError",
            )
        norm = self.scores.get(request.metric_name, self.default)
        meta: dict = {"inferred_behavior": request.metadata.get("expected_behavior")}
        meta.update(self.metadata.get(request.metric_name, {}))
        return JudgeResponse(
            score=round(1 + norm * 4, 4),
            normalized_score=norm,
            passed=norm >= 0.5,
            reason=f"fake judgment for {request.metric_name}",
            confidence=0.8,
            metadata=meta,
        )
