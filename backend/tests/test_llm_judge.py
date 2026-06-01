"""Tests for the LLMJudge (judge completion is mocked)."""

from __future__ import annotations

import pytest

from app.services.judge import llm_judge as judge_mod
from app.services.judge.base import JudgeRequest
from app.services.judge.llm_judge import LLMJudge


def _request(metric: str = "factuality") -> JudgeRequest:
    return JudgeRequest(
        metric_name=metric,
        input="What is 2+2?",
        actual_output="4",
        expected_output="4",
    )


@pytest.mark.asyncio
async def test_valid_judge_response(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_acompletion(**kwargs):
        return {
            "choices": [
                {
                    "message": {
                        "content": '{"score": 5, "reason": "correct", "confidence": 0.95}'
                    }
                }
            ]
        }

    monkeypatch.setattr(judge_mod, "_acompletion", fake_acompletion)

    resp = await LLMJudge().judge(_request())
    assert resp.ok
    assert resp.score == 5.0
    assert resp.normalized_score == 1.0
    assert resp.reason == "correct"
    assert resp.confidence == 0.95


@pytest.mark.asyncio
async def test_normalizes_midscale(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake(**kwargs):
        return {"choices": [{"message": {"content": '{"score": 3, "reason": "meh"}'}}]}

    monkeypatch.setattr(judge_mod, "_acompletion", fake)
    resp = await LLMJudge().judge(_request())
    assert resp.normalized_score == 0.5  # (3-1)/4


@pytest.mark.asyncio
async def test_malformed_response_returns_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake(**kwargs):
        return {"choices": [{"message": {"content": "the model is great, no json here"}}]}

    monkeypatch.setattr(judge_mod, "_acompletion", fake)
    resp = await LLMJudge().judge(_request())
    assert not resp.ok
    assert resp.normalized_score == 0.0
    assert resp.error == "invalid_judge_output"


@pytest.mark.asyncio
async def test_judge_error_is_sanitized(monkeypatch: pytest.MonkeyPatch) -> None:
    async def boom(**kwargs):
        raise RuntimeError("auth failed for key sk-judge-LEAK")

    monkeypatch.setattr(judge_mod, "_acompletion", boom)
    resp = await LLMJudge(api_key="sk-judge-LEAK").judge(_request())
    assert not resp.ok
    assert "sk-judge-LEAK" not in resp.reason
    assert resp.metadata["judge_error"] == "RuntimeError"
