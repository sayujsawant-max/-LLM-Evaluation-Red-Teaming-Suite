"""Report endpoints (placeholder — Phase 11 implements PDF/JSON/CSV export)."""

from __future__ import annotations

from fastapi import APIRouter

from app.schemas.common import PlaceholderListResponse

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("", response_model=PlaceholderListResponse, summary="List reports")
async def list_reports() -> PlaceholderListResponse:
    """List exportable reports.

    Phase 11 will generate PDF (WeasyPrint), JSON, and CSV reports plus the
    GitHub PR scorecard comment formatter.
    """
    return PlaceholderListResponse(
        message="Reports will be implemented in Phase 11 (PDF/JSON/CSV export).",
    )
