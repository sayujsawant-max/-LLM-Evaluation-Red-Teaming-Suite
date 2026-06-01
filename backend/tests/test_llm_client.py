"""Unit tests for the litellm-backed LLMClient (completion wrapper mocked)."""

from __future__ import annotations

import pytest

from app.services import llm_client as llm_mod
from app.services.llm_client import LLMClient, _build_model_string


@pytest.mark.parametrize(
    ("provider", "model", "expected"),
    [
        ("openai", "gpt-4o", "gpt-4o"),
        ("anthropic", "claude-3-5-sonnet", "anthropic/claude-3-5-sonnet"),
        ("gemini", "gemini-1.5-pro", "gemini/gemini-1.5-pro"),
        ("ollama", "llama3", "ollama/llama3"),
        ("custom", "my-model", "openai/my-model"),
    ],
)
def test_build_model_string(provider: str, model: str, expected: str) -> None:
    assert _build_model_string(provider, model) == expected


@pytest.mark.asyncio
async def test_successful_connection(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_acompletion(**kwargs: object) -> dict:
        assert kwargs["model"] == "gpt-4o"
        return {
            "choices": [{"message": {"content": "EvalForge provider connection OK"}}],
            "usage": {
                "prompt_tokens": 12,
                "completion_tokens": 7,
                "total_tokens": 19,
            },
        }

    monkeypatch.setattr(llm_mod, "_acompletion", fake_acompletion)

    result = await LLMClient().test_provider_connection(
        provider="openai", model="gpt-4o", api_key="sk-secret"
    )
    assert result.success is True
    assert result.response_text == "EvalForge provider connection OK"
    assert result.total_tokens == 19


@pytest.mark.asyncio
async def test_failed_connection_sanitizes_key(monkeypatch: pytest.MonkeyPatch) -> None:
    async def boom(**kwargs: object) -> dict:
        raise RuntimeError("auth failed for key sk-secret-LEAK")

    monkeypatch.setattr(llm_mod, "_acompletion", boom)

    result = await LLMClient().test_provider_connection(
        provider="openai", model="gpt-4o", api_key="sk-secret-LEAK"
    )
    assert result.success is False
    assert result.error is not None
    assert "sk-secret-LEAK" not in result.error
    assert "***" in result.error
