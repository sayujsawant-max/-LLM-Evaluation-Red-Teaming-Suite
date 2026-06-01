"""Red-team endpoints (placeholder — Phase 7 implements the attack harness)."""

from __future__ import annotations

from fastapi import APIRouter

from app.schemas.common import PlaceholderListResponse

router = APIRouter(prefix="/redteam", tags=["redteam"])


@router.get(
    "/attacks", response_model=PlaceholderListResponse, summary="List red-team attacks"
)
async def list_attacks() -> PlaceholderListResponse:
    """List available red-team attacks (built-in + custom).

    Phase 7 ships 24 built-in attacks across 10 categories with severity gating.
    All payloads use benign proxy tasks — see docs/redteam-safety.md.
    """
    return PlaceholderListResponse(
        message="Red-team harness will be implemented in Phase 7 (benign payloads only).",
    )


@router.get("/runs", response_model=PlaceholderListResponse, summary="List red-team runs")
async def list_runs() -> PlaceholderListResponse:
    """List red-team run sessions with risk scores."""
    return PlaceholderListResponse(
        message="Red-team runs will be implemented in Phase 7.",
    )
