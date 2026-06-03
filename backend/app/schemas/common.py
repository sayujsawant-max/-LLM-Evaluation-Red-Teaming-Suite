"""Shared Pydantic schemas used across routers."""

from __future__ import annotations

from pydantic import BaseModel, Field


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
