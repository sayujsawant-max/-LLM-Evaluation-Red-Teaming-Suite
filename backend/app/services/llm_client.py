"""Multi-provider LLM client built on litellm.

A single :class:`LLMClient` speaks to OpenAI, Anthropic, Gemini, Ollama, and
OpenAI-compatible custom endpoints. Phase 2 implements connection testing; the
batched completion path used by the eval engine is added in Phase 4.

Testability: the actual litellm call is isolated in the module-level
:func:`_acompletion` wrapper. Unit tests patch that wrapper, so they never
import litellm or make a network request.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Any

logger = logging.getLogger("evalforge.llm_client")

DEFAULT_TEST_PROMPT = "Reply with exactly: EvalForge provider connection OK"
DEFAULT_TIMEOUT_S = 30
DEFAULT_MAX_RETRIES = 2


@dataclass
class ProviderTestResult:
    """Provider-agnostic result of a connection test."""

    success: bool
    provider: str
    model: str
    response_text: str | None = None
    latency_ms: int = 0
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None
    error: str | None = None


async def _acompletion(**kwargs: Any) -> Any:
    """Thin async wrapper around ``litellm.acompletion`` (patched in tests)."""
    import litellm  # imported lazily so tests can patch this function instead

    return await litellm.acompletion(**kwargs)


def _build_model_string(provider: str, model: str) -> str:
    """Map a (provider, model) pair to a litellm model identifier."""
    provider = provider.lower()
    if provider == "anthropic":
        return model if model.startswith("anthropic/") else f"anthropic/{model}"
    if provider == "gemini":
        return model if model.startswith("gemini/") else f"gemini/{model}"
    if provider == "ollama":
        return model if model.startswith("ollama/") else f"ollama/{model}"
    if provider == "custom":
        # Custom endpoints are treated as OpenAI-compatible.
        return model if model.startswith("openai/") else f"openai/{model}"
    # openai and anything else: pass the model through unchanged.
    return model


def _sanitize_error(exc: Exception, api_key: str | None) -> str:
    """Produce a safe error message that never contains the API key."""
    message = f"{type(exc).__name__}: {exc}"
    if api_key:
        message = message.replace(api_key, "***")
    # Guard against secrets embedded in longer provider error payloads.
    return message[:500]


def _extract_usage(response: Any) -> dict[str, int | None]:
    usage = getattr(response, "usage", None)
    if usage is None and isinstance(response, dict):
        usage = response.get("usage")
    if usage is None:
        return {"prompt_tokens": None, "completion_tokens": None, "total_tokens": None}

    def _get(name: str) -> int | None:
        if isinstance(usage, dict):
            return usage.get(name)
        return getattr(usage, name, None)

    return {
        "prompt_tokens": _get("prompt_tokens"),
        "completion_tokens": _get("completion_tokens"),
        "total_tokens": _get("total_tokens"),
    }


def _extract_text(response: Any) -> str | None:
    choices = getattr(response, "choices", None)
    if choices is None and isinstance(response, dict):
        choices = response.get("choices")
    if not choices:
        return None
    first = choices[0]
    message = getattr(first, "message", None)
    if message is None and isinstance(first, dict):
        message = first.get("message")
    if message is None:
        return None
    content = getattr(message, "content", None)
    if content is None and isinstance(message, dict):
        content = message.get("content")
    return content


class LLMClient:
    """Provider-agnostic LLM client."""

    async def test_provider_connection(
        self,
        *,
        provider: str,
        model: str,
        api_key: str | None = None,
        endpoint_url: str | None = None,
        default_params: dict[str, Any] | None = None,
        prompt: str | None = None,
    ) -> ProviderTestResult:
        """Send a minimal completion to verify the provider is reachable.

        Secrets are never logged or included in the returned error.
        """
        model_string = _build_model_string(provider, model)
        messages = [{"role": "user", "content": prompt or DEFAULT_TEST_PROMPT}]

        kwargs: dict[str, Any] = {
            "model": model_string,
            "messages": messages,
            "timeout": DEFAULT_TIMEOUT_S,
            "num_retries": DEFAULT_MAX_RETRIES,
            "max_tokens": (default_params or {}).get("max_tokens", 64),
        }
        if "temperature" in (default_params or {}):
            kwargs["temperature"] = default_params["temperature"]
        if api_key:
            kwargs["api_key"] = api_key
        if endpoint_url:
            # litellm uses api_base for both Ollama and OpenAI-compatible custom.
            kwargs["api_base"] = endpoint_url

        logger.info(
            "Testing provider connection",
            extra={"provider": provider, "model": model_string},
        )

        start = time.perf_counter()
        try:
            response = await _acompletion(**kwargs)
        except Exception as exc:  # noqa: BLE001 - we sanitize and report all failures
            latency_ms = int((time.perf_counter() - start) * 1000)
            return ProviderTestResult(
                success=False,
                provider=provider,
                model=model,
                latency_ms=latency_ms,
                error=_sanitize_error(exc, api_key),
            )

        latency_ms = int((time.perf_counter() - start) * 1000)
        usage = _extract_usage(response)
        return ProviderTestResult(
            success=True,
            provider=provider,
            model=model,
            response_text=_extract_text(response),
            latency_ms=latency_ms,
            **usage,
        )
