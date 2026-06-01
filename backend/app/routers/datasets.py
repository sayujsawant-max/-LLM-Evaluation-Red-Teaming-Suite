"""Dataset endpoints (placeholder — Phase 3 implements upload/versioning)."""

from __future__ import annotations

from fastapi import APIRouter

from app.schemas.common import PlaceholderListResponse

router = APIRouter(prefix="/datasets", tags=["datasets"])


@router.get("", response_model=PlaceholderListResponse, summary="List datasets")
async def list_datasets() -> PlaceholderListResponse:
    """List evaluation datasets.

    Phase 3 will support JSONL/CSV upload to object storage, row preview, and
    immutable versioning (fork).
    """
    return PlaceholderListResponse(
        message="Datasets will be implemented in Phase 3 (upload + versioning).",
    )
