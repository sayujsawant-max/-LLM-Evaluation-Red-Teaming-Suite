"""Shared Pydantic schemas used across routers."""

from __future__ import annotations

from typing import Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class HealthResponse(BaseModel):
    """Response for the liveness/readiness/version endpoints."""

    status: str = Field(..., examples=["ok"])
    service: str = Field(..., examples=["evalforge-api"])
    version: str = Field(..., examples=["0.1.0"])


class ReadyResponse(HealthResponse):
    """Readiness response with dependency checks."""

    checks: dict[str, bool] = Field(
        default_factory=dict,
        examples=[{"database": True, "redis": True}],
    )


class MessageResponse(BaseModel):
    """Generic message envelope for placeholder endpoints."""

    message: str


class PlaceholderListResponse(BaseModel, Generic[T]):
    """Standard list envelope returned by Phase 1 placeholder routers.

    The shape matches what the real paginated endpoints will return in later
    phases, so the frontend API client can be written against it now.
    """

    items: list[T] = Field(default_factory=list)
    total: int = 0
    message: str = "Not yet implemented — placeholder endpoint."
