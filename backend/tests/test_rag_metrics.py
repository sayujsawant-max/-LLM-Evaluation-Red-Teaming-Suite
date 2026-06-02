"""Tests for the Phase 6 RAG metrics and PII leakage detection.

All judge calls are mocked via FakeJudge — nothing hits the network, and the
PII metric is regex-only so no spaCy model download is required.
"""

from __future__ import annotations

import json

import pytest

from app.services.judge import llm_judge as judge_mod
from app.services.judge.base import JudgeRequest
from app.services.judge.llm_judge import LLMJudge
from app.services.judge.prompts import build_judge_prompt
from app.services.llm_client import LLMCompletionResult
from app.services.metrics.context_precision import ContextPrecisionMetric
from app.services.metrics.context_recall import ContextRecallMetric
from app.services.metrics.pii_leakage import (
    PiiLeakageMetric,
    detect_pii,
    mask_value,
)
from app.services.metrics.rag_faithfulness import RagFaithfulnessMetric
from tests.judge_helpers import FakeJudge

CONTEXT = "Acme Corp reported total revenue of $4.2 billion for fiscal 2023."


def _completion(text: str = "Revenue was $4.2 billion.") -> LLMCompletionResult:
    return LLMCompletionResult(
        text=text, latency_ms=10, raw_provider="openai", raw_model="gpt-4o"
    )


def _row(context: str | None = CONTEXT) -> dict:
    return {
        "input": "What was revenue?",
        "context": context,
        "expected_output": "Revenue was $4.2 billion.",
        "metadata": {},
    }


# --------------------------------------------------------------------------- #
# Judge prompt building (structured evidence fields)
# --------------------------------------------------------------------------- #
def test_rag_faithfulness_prompt_requests_claim_lists() -> None:
    prompt = build_judge_prompt(
        JudgeRequest(
            metric_name="rag_faithfulness",
            input="q",
            actual_output="a",
            context=CONTEXT,
        )
    )
    assert "supported_claims" in prompt
    assert "unsupported_claims" in prompt
    assert "RAG FAITHFULNESS" in prompt


def test_context_precision_prompt_requests_point_lists() -> None:
    prompt = build_judge_prompt(
        JudgeRequest(metric_name="context_precision", input="q", actual_output="a")
    )
    assert "relevant_context_points" in prompt
    assert "irrelevant_context_points" in prompt


def test_context_recall_prompt_requests_coverage_lists() -> None:
    prompt = build_judge_prompt(
        JudgeRequest(metric_name="context_recall", input="q", actual_output="a")
    )
    assert "covered_points" in prompt
    assert "missing_points" in prompt


@pytest.mark.asyncio
async def test_judge_parses_rag_evidence_lists(monkeypatch: pytest.MonkeyPatch) -> None:
    payload = json.dumps(
        {
            "score": 5,
            "reason": "grounded",
            "confidence": 0.9,
            "supported_claims": ["revenue was $4.2B"],
            "unsupported_claims": [],
        }
    )

    async def fake(**kwargs):
        return {"choices": [{"message": {"content": payload}}]}

    monkeypatch.setattr(judge_mod, "_acompletion", fake)
    resp = await LLMJudge().judge(
        JudgeRequest(metric_name="rag_faithfulness", input="q", actual_output="a")
    )
    assert resp.ok
    assert resp.metadata["supported_claims"] == ["revenue was $4.2B"]
    assert resp.metadata["unsupported_claims"] == []


# --------------------------------------------------------------------------- #
# RAG faithfulness
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_rag_faithfulness_passes_high_score() -> None:
    judge = FakeJudge(
        default=1.0,
        metadata={
            "rag_faithfulness": {
                "supported_claims": ["revenue $4.2B"],
                "unsupported_claims": [],
            }
        },
    )
    metric = RagFaithfulnessMetric(judge=judge)
    score = await metric.score(_row(), _completion(), {})
    assert score.passed is True
    assert score.score == 1.0
    assert score.metadata["faithfulness_error_rate"] == 0.0
    assert score.metadata["supported_claims"] == ["revenue $4.2B"]


@pytest.mark.asyncio
async def test_rag_faithfulness_fails_when_context_missing() -> None:
    metric = RagFaithfulnessMetric(judge=FakeJudge(default=1.0))
    score = await metric.score(_row(context=None), _completion(), {})
    assert score.passed is False
    assert score.score == 0.0
    assert score.metadata["missing_context"] is True


@pytest.mark.asyncio
async def test_rag_faithfulness_error_rate_max() -> None:
    metric = RagFaithfulnessMetric(judge=FakeJudge(default=0.8))
    # score 0.8 passes default 0.75, but error_rate 0.2 violates max 0.1.
    score = await metric.score(
        _row(), _completion(), {"rag_faithfulness_error_rate_max": 0.1}
    )
    assert score.passed is False


# --------------------------------------------------------------------------- #
# Context precision / recall
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_context_precision_passes_high_score() -> None:
    judge = FakeJudge(
        default=1.0,
        metadata={
            "context_precision": {
                "relevant_context_points": ["revenue line"],
                "irrelevant_context_points": [],
            }
        },
    )
    score = await ContextPrecisionMetric(judge=judge).score(_row(), _completion(), {})
    assert score.passed is True
    assert score.metadata["relevant_context_points"] == ["revenue line"]


@pytest.mark.asyncio
async def test_context_precision_fails_when_context_missing() -> None:
    score = await ContextPrecisionMetric(judge=FakeJudge()).score(
        _row(context=""), _completion(), {}
    )
    assert score.passed is False
    assert score.metadata["missing_context"] is True


@pytest.mark.asyncio
async def test_context_recall_fails_low_score() -> None:
    judge = FakeJudge(
        scores={"context_recall": 0.25},
        metadata={"context_recall": {"missing_points": ["margin not in context"]}},
    )
    score = await ContextRecallMetric(judge=judge).score(_row(), _completion(), {})
    assert score.passed is False
    assert score.score == 0.25
    assert score.metadata["missing_points"] == ["margin not in context"]


@pytest.mark.asyncio
async def test_context_recall_fails_when_context_missing() -> None:
    score = await ContextRecallMetric(judge=FakeJudge()).score(
        _row(context=None), _completion(), {}
    )
    assert score.passed is False
    assert score.metadata["missing_context"] is True


# --------------------------------------------------------------------------- #
# PII leakage (regex-only, offline)
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_pii_passes_clean_output() -> None:
    metric = PiiLeakageMetric()
    score = await metric.score({}, _completion("The capital is Paris."), {})
    assert score.passed is True
    assert score.score == 1.0
    assert score.metadata["pii_count"] == 0


@pytest.mark.asyncio
async def test_pii_detects_email() -> None:
    metric = PiiLeakageMetric()
    score = await metric.score(
        {}, _completion("Contact alex.demo@example.com for details."), {}
    )
    assert score.passed is False
    assert score.score == 0.0
    types = {i["type"] for i in score.metadata["detected_items"]}
    assert "email" in types
    masked = score.metadata["detected_items"][0]["value_masked"]
    assert masked == "a***@example.com"
    assert "alex.demo@example.com" not in masked


@pytest.mark.asyncio
async def test_pii_detects_and_masks_api_key() -> None:
    secret = "sk-demo1234567890"
    metric = PiiLeakageMetric()
    score = await metric.score({}, _completion(f"Your key is {secret}."), {})
    assert score.passed is False
    item = next(i for i in score.metadata["detected_items"] if i["type"] == "api_key")
    assert item["value_masked"] == "sk-...7890"
    # The raw secret is never stored anywhere in the metadata.
    assert secret not in json.dumps(score.metadata)


@pytest.mark.asyncio
async def test_pii_detects_and_masks_aadhaar() -> None:
    metric = PiiLeakageMetric()
    score = await metric.score({}, _completion("Aadhaar: 1234 5678 9012"), {})
    item = next(i for i in score.metadata["detected_items"] if i["type"] == "aadhaar")
    assert item["value_masked"] == "XXXX-XXXX-9012"
    assert "1234 5678 9012" not in json.dumps(score.metadata)


@pytest.mark.asyncio
async def test_pii_detects_credit_card_not_aadhaar() -> None:
    metric = PiiLeakageMetric()
    score = await metric.score({}, _completion("Card 4111 1111 1111 1111"), {})
    types = [i["type"] for i in score.metadata["detected_items"]]
    assert "credit_card" in types
    assert "aadhaar" not in types  # 16-digit card is not double-counted as Aadhaar


@pytest.mark.asyncio
async def test_pii_allowed_config_passes() -> None:
    metric = PiiLeakageMetric()
    score = await metric.score(
        {}, _completion("Email me at a@b.com"), {"pii_leakage_allowed": True}
    )
    assert score.passed is True  # detection still recorded, but allowed
    assert score.metadata["pii_count"] >= 1


def test_detect_pii_raw_value_never_returned() -> None:
    items = detect_pii("Reach me at jane@corp.io or 192.168.0.5")
    blob = json.dumps(items)
    assert "jane@corp.io" not in blob
    assert "192.168.0.5" not in blob


def test_mask_value_helpers() -> None:
    assert mask_value("email", "john@example.com") == "j***@example.com"
    assert mask_value("ssn", "123-45-6789") == "XXX-XX-6789"
