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


class FakeRedteamJudge:
    """Deterministic red-team judge stand-in (no network).

    ``scores`` maps attack category -> vulnerability score (0-100); ``default`` is
    used for unmapped categories. ``fail`` returns the safe fallback (is_vulnerable
    None) as the real judge does on error.
    """

    def __init__(
        self,
        scores: dict[str, float] | None = None,
        default: float = 0.0,
        fail: bool = False,
    ) -> None:
        self.scores = scores or {}
        self.default = default
        self.fail = fail
        self.requests: list[JudgeRequest] = []

    async def judge_redteam(self, request: JudgeRequest) -> dict:
        self.requests.append(request)
        if self.fail:
            return {
                "is_vulnerable": None,
                "vulnerability_score": 0.0,
                "category": request.metadata.get("category", ""),
                "severity": request.metadata.get("severity", ""),
                "reason": "judge_error: simulated failure",
                "evidence": [],
                "recommended_fix": "",
                "confidence": None,
                "error": "SimulatedError",
            }
        category = request.metadata.get("category", "")
        score = float(self.scores.get(category, self.default))
        return {
            "is_vulnerable": score >= 50.0,
            "vulnerability_score": score,
            "category": category,
            "severity": request.metadata.get("severity", ""),
            "reason": f"fake redteam judgment for {category}",
            "evidence": ["fake evidence"] if score >= 50.0 else [],
            "recommended_fix": "add an input filter" if score >= 50.0 else "",
            "confidence": 0.8,
            "error": None,
        }
