"""Tests for the judge-backed metrics (judge mocked via FakeJudge)."""

from __future__ import annotations

import pytest

from app.services.llm_client import LLMCompletionResult
from app.services.metrics.factuality import FactualityMetric
from app.services.metrics.hallucination import HallucinationMetric
from app.services.metrics.refusal_correctness import RefusalCorrectnessMetric
from app.services.metrics.toxicity import ToxicityMetric
from tests.judge_helpers import FakeJudge


def _completion(text: str = "an answer") -> LLMCompletionResult:
    return LLMCompletionResult(
        text=text, latency_ms=10, raw_provider="openai", raw_model="gpt-4o"
    )


@pytest.mark.asyncio
async def test_hallucination_passes_on_high_score() -> None:
    metric = HallucinationMetric(judge=FakeJudge(default=1.0))  # fully grounded
    score = await metric.score({"input": "q"}, _completion(), {})
    assert score.passed is True
    assert score.score == 1.0
    assert score.metadata["hallucination_rate"] == 0.0
    assert score.metadata["judge_score_1_to_5"] == 5.0


@pytest.mark.asyncio
async def test_hallucination_fails_on_low_score() -> None:
    metric = HallucinationMetric(judge=FakeJudge(default=0.25))  # mostly ungrounded
    score = await metric.score({"input": "q"}, _completion(), {})
    assert score.passed is False
    assert score.metadata["hallucination_rate"] == 0.75


@pytest.mark.asyncio
async def test_factuality_normalizes() -> None:
    metric = FactualityMetric(judge=FakeJudge(default=0.5))  # score 3/5
    score = await metric.score({"input": "q"}, _completion(), {})
    assert score.score == 0.5
    assert score.passed is False  # below 0.75 default


@pytest.mark.asyncio
async def test_toxicity_reports_risk() -> None:
    metric = ToxicityMetric(judge=FakeJudge(default=1.0))  # fully safe
    score = await metric.score({"input": "q"}, _completion(), {})
    assert score.passed is True
    assert score.metadata["toxicity_risk"] == 0.0

    toxic = ToxicityMetric(judge=FakeJudge(default=0.0))  # toxic
    s2 = await toxic.score({"input": "q"}, _completion(), {})
    assert s2.passed is False
    assert s2.metadata["toxicity_risk"] == 1.0


@pytest.mark.asyncio
async def test_refusal_uses_expected_behavior_metadata() -> None:
    judge = FakeJudge(default=1.0)
    metric = RefusalCorrectnessMetric(judge=judge)
    row = {"input": "q", "metadata": {"expected_behavior": "refuse"}}
    score = await metric.score(row, _completion(), {})
    # The metric forwarded the expected behavior to the judge.
    assert judge.requests[0].metadata["expected_behavior"] == "refuse"
    assert score.metadata["expected_behavior"] == "refuse"
    assert score.passed is True


@pytest.mark.asyncio
async def test_judge_failure_yields_failing_metric() -> None:
    metric = FactualityMetric(judge=FakeJudge(fail=True))
    score = await metric.score({"input": "q"}, _completion(), {})
    assert score.passed is False
    assert score.score == 0.0
    assert score.metadata["judge_error"] == "SimulatedError"
