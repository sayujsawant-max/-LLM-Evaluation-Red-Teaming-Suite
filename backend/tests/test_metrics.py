"""Tests for the Phase 4 deterministic metrics."""

from __future__ import annotations

import pytest

from app.services.llm_client import LLMCompletionResult
from app.services.metrics.cost import CostMetric
from app.services.metrics.latency import LatencyMetric
from app.services.metrics.relevance import RelevanceMetric, jaccard_similarity


def _completion(text: str = "", latency_ms: int = 100, cost: float = 0.0):
    return LLMCompletionResult(
        text=text,
        latency_ms=latency_ms,
        raw_provider="openai",
        raw_model="gpt-4o",
        cost_usd=cost,
    )


@pytest.mark.asyncio
async def test_relevance_uses_expected_output() -> None:
    row = {"input": "What is the capital of France?", "expected_output": "Paris"}
    completion = _completion(text="The capital is Paris.")
    score = await RelevanceMetric().score(row, completion, {})
    assert score.metadata["basis"] == "expected_output"
    assert score.score > 0  # "paris" overlaps
    assert score.passed is True


@pytest.mark.asyncio
async def test_relevance_falls_back_to_input() -> None:
    row = {"input": "Tell me about photosynthesis in plants", "expected_output": None}
    completion = _completion(text="Photosynthesis in plants converts light energy.")
    score = await RelevanceMetric().score(row, completion, {})
    assert score.metadata["basis"] == "input"
    assert score.score > 0


@pytest.mark.asyncio
async def test_relevance_below_threshold_fails() -> None:
    row = {"input": "x", "expected_output": "alpha beta gamma"}
    completion = _completion(text="completely unrelated words here")
    score = await RelevanceMetric().score(row, completion, {"answer_relevance_min": 0.5})
    assert score.passed is False


def test_jaccard_basic() -> None:
    assert jaccard_similarity("the cat sat", "the cat sat") == 1.0
    assert jaccard_similarity("apple", "orange") == 0.0


@pytest.mark.asyncio
async def test_latency_pass_and_fail() -> None:
    metric = LatencyMetric()
    ok = await metric.score({}, _completion(latency_ms=500), {"latency_ms_max": 1000})
    assert ok.passed is True
    bad = await metric.score({}, _completion(latency_ms=5000), {"latency_ms_max": 1000})
    assert bad.passed is False
    assert bad.score == 5000.0


@pytest.mark.asyncio
async def test_cost_pass_and_fail() -> None:
    metric = CostMetric()
    ok = await metric.score({}, _completion(cost=0.01), {"cost_usd_max": 0.10})
    assert ok.passed is True
    bad = await metric.score({}, _completion(cost=0.5), {"cost_usd_max": 0.10})
    assert bad.passed is False
