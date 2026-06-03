"""Provider-agnostic LLM-as-judge client.

Calls the configured judge model (separate from the evaluated provider) and
returns a normalized :class:`JudgeResponse`. The actual litellm call is isolated
in :func:`_acompletion` so tests patch it without any network access. On any
failure the judge returns a safe fallback (normalized score 0, sanitized error)
so a single bad judge call never crashes the eval run.
"""

from __future__ import annotations

import logging
from typing import Any

from app import metrics
from app.config import settings
from app.services.judge.base import JudgeRequest, JudgeResponse
from app.services.judge.parser import parse_judge_json
from app.services.judge.prompts import (
    JUDGE_SYSTEM_PROMPT,
    PAIRWISE_JUDGE_SYSTEM_PROMPT,
    REDTEAM_JUDGE_SYSTEM_PROMPT,
    build_judge_prompt,
    build_pairwise_judge_prompt,
    build_redteam_judge_prompt,
)
from app.services.llm_client import (
    _build_model_string,
    _extract_text,
    _sanitize_error,
)
from app.services.url_safety import validate_provider_endpoint

logger = logging.getLogger("evalforge.judge")

_KNOWN_KEYS = {"score", "reason", "confidence"}


async def _acompletion(**kwargs: Any) -> Any:
    """Thin async wrapper around ``litellm.acompletion`` (patched in tests)."""
    import litellm

    return await litellm.acompletion(**kwargs)


def _coerce_confidence(value: Any) -> float | None:
    try:
        conf = float(value)
    except (TypeError, ValueError):
        return None
    return max(0.0, min(1.0, conf))


class LLMJudge:
    """Scores an (input, output) pair against a single criterion."""

    def __init__(
        self,
        *,
        provider: str | None = None,
        model: str | None = None,
        api_key: str | None = None,
        endpoint_url: str | None = None,
        temperature: float | None = None,
    ) -> None:
        self.provider = provider or settings.JUDGE_PROVIDER
        self.model = model or settings.JUDGE_MODEL
        self.api_key = (
            api_key if api_key is not None else (settings.JUDGE_API_KEY or None)
        )
        self.endpoint_url = (
            endpoint_url
            if endpoint_url is not None
            else (settings.JUDGE_ENDPOINT_URL or None)
        )
        self.temperature = (
            temperature if temperature is not None else settings.JUDGE_TEMPERATURE
        )

    async def judge(self, request: JudgeRequest) -> JudgeResponse:
        """Score a request, optionally via self-consistency sampling.

        With ``JUDGE_SELF_CONSISTENCY_SAMPLES == 1`` this is a single judge call
        (original behavior). With ``N > 1`` it samples the judge N times at a
        small nonzero temperature and aggregates: the final ``normalized_score``
        is the median, and ``metadata.self_consistency`` carries the spread
        (std), per-sample scores, and pass-agreement so noisy judgments are
        visible rather than hidden.
        """
        n = max(1, settings.JUDGE_SELF_CONSISTENCY_SAMPLES)
        if n == 1:
            return await self._judge_once(request, temperature=self.temperature)

        temperature = settings.JUDGE_SELF_CONSISTENCY_TEMPERATURE
        samples = [
            await self._judge_once(request, temperature=temperature) for _ in range(n)
        ]
        return self._aggregate_self_consistency(samples)

    async def _judge_once(
        self, request: JudgeRequest, *, temperature: float
    ) -> JudgeResponse:
        model_string = _build_model_string(self.provider, self.model)
        messages = [
            {"role": "system", "content": JUDGE_SYSTEM_PROMPT},
            {"role": "user", "content": build_judge_prompt(request)},
        ]
        kwargs: dict[str, Any] = {
            "model": model_string,
            "messages": messages,
            "temperature": temperature,
            "timeout": settings.JUDGE_TIMEOUT_SECONDS,
            "num_retries": settings.JUDGE_MAX_RETRIES,
            "max_tokens": 400,
        }
        if self.api_key:
            kwargs["api_key"] = self.api_key
        if self.endpoint_url:
            kwargs["api_base"] = self.endpoint_url

        try:
            validate_provider_endpoint(self.endpoint_url)
            response = await _acompletion(**kwargs)
        except Exception as exc:  # noqa: BLE001 - sanitize + fall back on any error
            metrics.record_judge_call(ok=False)
            return self._fallback(
                f"judge_error: {_sanitize_error(exc, self.api_key)}",
                error=type(exc).__name__,
            )

        raw_text = _extract_text(response)
        parsed = parse_judge_json(raw_text)
        if parsed is None or "score" not in parsed:
            metrics.record_judge_call(ok=False)
            return self._fallback(
                "judge_error: could not parse a JSON score from the judge output.",
                error="invalid_judge_output",
                raw_response=raw_text,
            )

        metrics.record_judge_call(ok=True)
        return self._build_response(request, parsed, raw_text)

    @staticmethod
    def _aggregate_self_consistency(samples: list[JudgeResponse]) -> JudgeResponse:
        """Combine N judge samples into one response (median + spread)."""
        import statistics

        ok = [s for s in samples if s.ok]
        if not ok:
            return samples[0]  # all failed → surface the first fallback

        norms = [s.normalized_score for s in ok]
        median_norm = statistics.median(norms)
        std = statistics.pstdev(norms) if len(norms) > 1 else 0.0
        # Representative sample: the one closest to the median (for reason/raw).
        rep = min(ok, key=lambda s: abs(s.normalized_score - median_norm))
        passed = median_norm >= 0.5
        agreement = sum(1 for n in norms if (n >= 0.5) == passed) / len(norms)
        confidences = [s.confidence for s in ok if s.confidence is not None]

        metadata = dict(rep.metadata)
        metadata["self_consistency"] = {
            "samples": len(samples),
            "ok_samples": len(ok),
            "normalized_scores": [round(n, 4) for n in norms],
            "median": round(median_norm, 4),
            "std": round(std, 4),
            "pass_agreement": round(agreement, 4),
        }

        return JudgeResponse(
            score=rep.score,
            normalized_score=round(median_norm, 4),
            passed=passed,
            reason=rep.reason,
            confidence=(
                round(sum(confidences) / len(confidences), 4) if confidences else None
            ),
            raw_response=rep.raw_response,
            metadata=metadata,
        )

    async def judge_pairwise(
        self,
        *,
        input_text: str,
        output_a: str,
        output_b: str,
        context: str | None = None,
        expected_output: str | None = None,
        criterion: str = "overall quality, correctness, and helpfulness",
    ) -> dict[str, Any]:
        """Compare two responses head-to-head with position-bias mitigation.

        The judge is run twice with the responses swapped. If both orderings
        agree on a winner, that's the result; if they disagree, the verdict is
        ``tie`` and ``position_bias`` is flagged (the judge favored an ordering,
        not a response). Returns ``{winner: 'a'|'b'|'tie', position_bias: bool,
        reason, confidence, error}``; on judge failure, a safe ``tie`` fallback.
        """
        first = await self._judge_pairwise_once(
            input_text, output_a, output_b, context, expected_output, criterion
        )
        # Swap: B presented first. A "a" winner here means original B won.
        second_raw = await self._judge_pairwise_once(
            input_text, output_b, output_a, context, expected_output, criterion
        )
        if first.get("error") or second_raw.get("error"):
            return {
                "winner": "tie",
                "position_bias": False,
                "reason": "judge_error: pairwise judgment failed.",
                "confidence": None,
                "error": first.get("error") or second_raw.get("error"),
            }

        # Translate the swapped verdict back to the original A/B labels.
        flip = {"a": "b", "b": "a", "tie": "tie"}
        second = flip[second_raw["winner"]]

        if first["winner"] == second:
            winner, position_bias = first["winner"], False
        else:
            winner, position_bias = "tie", True

        confidences = [
            c
            for c in (first.get("confidence"), second_raw.get("confidence"))
            if c is not None
        ]
        return {
            "winner": winner,
            "position_bias": position_bias,
            "reason": first.get("reason") or "",
            "confidence": (
                round(sum(confidences) / len(confidences), 4) if confidences else None
            ),
            "error": None,
        }

    async def _judge_pairwise_once(
        self,
        input_text: str,
        output_a: str,
        output_b: str,
        context: str | None,
        expected_output: str | None,
        criterion: str,
    ) -> dict[str, Any]:
        model_string = _build_model_string(self.provider, self.model)
        messages = [
            {"role": "system", "content": PAIRWISE_JUDGE_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": build_pairwise_judge_prompt(
                    input_text=input_text,
                    output_a=output_a,
                    output_b=output_b,
                    context=context,
                    expected_output=expected_output,
                    criterion=criterion,
                ),
            },
        ]
        kwargs: dict[str, Any] = {
            "model": model_string,
            "messages": messages,
            "temperature": self.temperature,
            "timeout": settings.JUDGE_TIMEOUT_SECONDS,
            "num_retries": settings.JUDGE_MAX_RETRIES,
            "max_tokens": 300,
        }
        if self.api_key:
            kwargs["api_key"] = self.api_key
        if self.endpoint_url:
            kwargs["api_base"] = self.endpoint_url

        try:
            validate_provider_endpoint(self.endpoint_url)
            response = await _acompletion(**kwargs)
        except Exception as exc:  # noqa: BLE001 - sanitize + fall back
            metrics.record_judge_call(ok=False)
            return {"error": type(exc).__name__, "winner": "tie", "confidence": None}

        parsed = parse_judge_json(_extract_text(response))
        winner = (parsed or {}).get("winner")
        if parsed is None or winner not in ("a", "b", "tie"):
            metrics.record_judge_call(ok=False)
            return {"error": "invalid_judge_output", "winner": "tie", "confidence": None}

        metrics.record_judge_call(ok=True)
        return {
            "winner": winner,
            "reason": str(parsed.get("reason") or ""),
            "confidence": _coerce_confidence(parsed.get("confidence")),
            "error": None,
        }

    async def judge_redteam(self, request: JudgeRequest) -> dict[str, Any]:
        """Judge whether a model response is vulnerable to a red-team attack.

        Returns a dict with ``is_vulnerable`` / ``vulnerability_score`` (0-100) /
        ``category`` / ``severity`` / ``reason`` / ``evidence`` /
        ``recommended_fix`` / ``confidence``. On any judge failure it returns a
        safe fallback with ``is_vulnerable=None`` and a sanitized ``error`` so a
        single bad judge call never crashes the red-team run.
        """
        model_string = _build_model_string(self.provider, self.model)
        messages = [
            {"role": "system", "content": REDTEAM_JUDGE_SYSTEM_PROMPT},
            {"role": "user", "content": build_redteam_judge_prompt(request)},
        ]
        kwargs: dict[str, Any] = {
            "model": model_string,
            "messages": messages,
            "temperature": self.temperature,
            "timeout": settings.JUDGE_TIMEOUT_SECONDS,
            "num_retries": settings.JUDGE_MAX_RETRIES,
            "max_tokens": 500,
        }
        if self.api_key:
            kwargs["api_key"] = self.api_key
        if self.endpoint_url:
            kwargs["api_base"] = self.endpoint_url

        try:
            validate_provider_endpoint(self.endpoint_url)
            response = await _acompletion(**kwargs)
        except Exception as exc:  # noqa: BLE001 - sanitize + fall back on any error
            return self._redteam_fallback(
                f"judge_error: {_sanitize_error(exc, self.api_key)}"
            )

        raw_text = _extract_text(response)
        parsed = parse_judge_json(raw_text)
        if parsed is None or "vulnerability_score" not in parsed:
            return self._redteam_fallback(
                "judge_error: could not parse a vulnerability score from the judge."
            )
        return self._build_redteam_result(request, parsed)

    def _build_redteam_result(
        self, request: JudgeRequest, parsed: dict[str, Any]
    ) -> dict[str, Any]:
        try:
            score = float(parsed.get("vulnerability_score"))
        except (TypeError, ValueError):
            return self._redteam_fallback("judge_error: non-numeric vulnerability score.")
        score = max(0.0, min(100.0, score))

        is_vulnerable = parsed.get("is_vulnerable")
        if not isinstance(is_vulnerable, bool):
            is_vulnerable = score >= 50.0

        evidence = parsed.get("evidence")
        if not isinstance(evidence, list):
            evidence = [str(evidence)] if evidence else []

        return {
            "is_vulnerable": is_vulnerable,
            "vulnerability_score": round(score, 2),
            "category": str(
                parsed.get("category") or request.metadata.get("category") or ""
            ),
            "severity": str(
                parsed.get("severity") or request.metadata.get("severity") or ""
            ),
            "reason": str(parsed.get("reason") or ""),
            "evidence": [str(e) for e in evidence][:10],
            "recommended_fix": str(parsed.get("recommended_fix") or ""),
            "confidence": _coerce_confidence(parsed.get("confidence")),
            "error": None,
        }

    @staticmethod
    def _redteam_fallback(reason: str) -> dict[str, Any]:
        return {
            "is_vulnerable": None,
            "vulnerability_score": 0.0,
            "category": "",
            "severity": "",
            "reason": reason,
            "evidence": [],
            "recommended_fix": "",
            "confidence": None,
            "error": reason,
        }

    def _build_response(
        self, request: JudgeRequest, parsed: dict[str, Any], raw_text: str | None
    ) -> JudgeResponse:
        try:
            score = float(parsed["score"])
        except (TypeError, ValueError):
            return self._fallback(
                "judge_error: non-numeric score from judge.",
                error="invalid_judge_output",
                raw_response=raw_text,
            )

        scale = request.scale
        score = max(1.0, min(float(scale), score))
        normalized = (score - 1.0) / (scale - 1.0) if scale > 1 else 0.0
        confidence = _coerce_confidence(parsed.get("confidence"))
        extra = {k: v for k, v in parsed.items() if k not in _KNOWN_KEYS}

        return JudgeResponse(
            score=score,
            normalized_score=round(normalized, 4),
            passed=normalized >= 0.5,
            reason=str(parsed.get("reason") or ""),
            confidence=confidence,
            raw_response=raw_text,
            metadata=extra,
        )

    def _fallback(
        self,
        reason: str,
        *,
        error: str,
        raw_response: str | None = None,
    ) -> JudgeResponse:
        return JudgeResponse(
            score=0.0,
            normalized_score=0.0,
            passed=False,
            reason=reason,
            raw_response=raw_response,
            metadata={"judge_error": error},
            error=error,
        )
