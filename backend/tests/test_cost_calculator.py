"""Tests for the approximate cost calculator."""

from __future__ import annotations

from app.services.cost_calculator import estimate_cost_usd


def test_known_model_cost() -> None:
    # gpt-4o: 0.0025/1k in, 0.01/1k out -> 1000 in + 1000 out = 0.0025 + 0.01
    cost = estimate_cost_usd("openai", "gpt-4o", 1000, 1000)
    assert cost == round(0.0025 + 0.01, 6)


def test_gpt_4o_mini_matches_before_gpt_4o() -> None:
    cost = estimate_cost_usd("openai", "gpt-4o-mini", 1000, 1000)
    assert cost == round(0.00015 + 0.0006, 6)


def test_unknown_model_is_zero() -> None:
    assert estimate_cost_usd("openai", "some-future-model", 1000, 1000) == 0.0


def test_ollama_is_free() -> None:
    assert estimate_cost_usd("ollama", "llama3", 5000, 5000) == 0.0


def test_handles_none_tokens() -> None:
    assert estimate_cost_usd("openai", "gpt-4o", None, None) == 0.0
