"""Eval suite endpoints (placeholder — Phase 5 implements the metric builder)."""

from __future__ import annotations

from fastapi import APIRouter

from app.schemas.common import PlaceholderListResponse

router = APIRouter(prefix="/eval-suites", tags=["eval-suites"])


@router.get("", response_model=PlaceholderListResponse, summary="List eval suites")
async def list_eval_suites() -> PlaceholderListResponse:
    """List evaluation suites (named collections of metrics + config)."""
    return PlaceholderListResponse(
        message="Eval suites will be implemented in Phase 4-5 (metric picker + config).",
    )
