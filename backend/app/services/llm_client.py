"""Multi-provider LLM client abstraction (stub).

Phase 2 implements this on top of ``litellm`` so a single interface speaks to
OpenAI, Anthropic, Gemini, Ollama, and OpenAI-compatible custom endpoints, with
retry/backoff and token accounting. Phase 1 ships the interface only — it makes
**no network calls**.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class CompletionResult:
    """Normalized completion result shape (provider-agnostic)."""

    text: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    latency_ms: int = 0
    cost_usd: float = 0.0


class LLMClient:
    """Provider-agnostic LLM client.

    Not implemented in Phase 1. Calling :meth:`complete` raises so nothing
    silently hits a provider before the integration phase.
    """

    async def complete(
        self,
        *,
        model: str,
        messages: list[dict[str, str]],
        with_retry: bool = True,
        **params: object,
    ) -> CompletionResult:
        raise NotImplementedError(
            "LLMClient.complete is implemented in Phase 2 (litellm integration)."
        )
