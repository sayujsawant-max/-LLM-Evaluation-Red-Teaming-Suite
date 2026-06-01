"""Pydantic schemas for LLM provider configuration."""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ProviderType(str, Enum):
    """Supported LLM provider kinds."""

    openai = "openai"
    anthropic = "anthropic"
    gemini = "gemini"
    ollama = "ollama"
    custom = "custom"


# Providers that require an API key (Ollama runs locally; custom may or may not).
KEY_REQUIRED_PROVIDERS = {
    ProviderType.openai,
    ProviderType.anthropic,
    ProviderType.gemini,
}


class ProviderBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=200, examples=["Production GPT-4o"])
    provider: ProviderType
    model: str = Field(..., min_length=1, examples=["gpt-4o"])
    endpoint_url: str | None = Field(
        default=None,
        description="Required for the 'custom' provider; base URL for Ollama.",
        examples=["http://localhost:11434"],
    )
    default_params: dict[str, Any] = Field(
        default_factory=dict,
        examples=[{"temperature": 0.0, "max_tokens": 256}],
    )
    is_active: bool = True


class ProviderCreate(ProviderBase):
    api_key: str | None = Field(
        default=None,
        description="Raw API key; encrypted before storage and never returned.",
    )

    @model_validator(mode="after")
    def _validate(self) -> ProviderCreate:
        if self.provider == ProviderType.custom and not self.endpoint_url:
            raise ValueError("endpoint_url is required for the 'custom' provider.")
        if self.provider in KEY_REQUIRED_PROVIDERS and not self.api_key:
            raise ValueError(f"api_key is required for provider '{self.provider.value}'.")
        return self


class ProviderUpdate(BaseModel):
    """Partial update. Omit ``api_key`` to keep the existing encrypted key."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=200)
    provider: ProviderType | None = None
    model: str | None = Field(default=None, min_length=1)
    endpoint_url: str | None = None
    default_params: dict[str, Any] | None = None
    is_active: bool | None = None
    # Omitted => keep existing key. Empty string => clear the key.
    api_key: str | None = None


class ProviderResponse(BaseModel):
    """Provider config as returned by the API — never includes the raw key."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    provider: str
    model: str
    endpoint_url: str | None = None
    masked_key: str | None = None
    default_params: dict[str, Any] = Field(default_factory=dict)
    is_active: bool
    created_at: datetime


class ProviderListResponse(BaseModel):
    items: list[ProviderResponse] = Field(default_factory=list)
    total: int = 0


class ProviderTestRequest(BaseModel):
    """Optional override prompt for a connection test."""

    prompt: str | None = None


class ProviderTestResponse(BaseModel):
    success: bool
    provider: str
    model: str
    response_text: str | None = None
    latency_ms: int = 0
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None
    error: str | None = None
