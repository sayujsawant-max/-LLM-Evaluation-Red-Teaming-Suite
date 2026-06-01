"""Provider config endpoints (placeholder — Phase 2 implements CRUD + key encryption)."""

from __future__ import annotations

from fastapi import APIRouter

from app.schemas.common import PlaceholderListResponse

router = APIRouter(prefix="/providers", tags=["providers"])


@router.get("", response_model=PlaceholderListResponse, summary="List provider configs")
async def list_providers() -> PlaceholderListResponse:
    """List configured LLM providers.

    Phase 2 will return real ``provider_configs`` rows (OpenAI, Anthropic,
    Gemini, Ollama, custom) with encrypted keys and connection testing.
    """
    return PlaceholderListResponse(
        message="Providers will be implemented in Phase 2 (litellm + encrypted keys).",
    )
