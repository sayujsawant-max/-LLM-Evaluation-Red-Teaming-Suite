"""Report & export endpoints (Phase 11).

Generate, preview, download, share, and delete reports for eval runs, red-team
runs, synthetic generations, CI gates, and the analytics leaderboard. Rendered
files (HTML/JSON/CSV/PDF/Markdown) are stored locally; this router never exposes
raw filesystem paths, provider keys, or unmasked PII.
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, Response, status
from fastapi.responses import Response as FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.deps import get_default_org
from app.models import Organization
from app.schemas.reports import (
    ReportArtifactListResponse,
    ReportCreateRequest,
    ReportGenerateResponse,
    ReportPreviewResponse,
    ReportShareResponse,
    SharedReportResponse,
)
from app.services.cleanup import cleanup_expired_reports
from app.services.report_gen import ReportService, share_url_for

router = APIRouter(prefix="/reports", tags=["reports"])


def _file_response(content: bytes, content_type: str, filename: str) -> FileResponse:
    return FileResponse(
        content=content,
        media_type=content_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# --------------------------------------------------------------------------- #
# List / preview / generate
# --------------------------------------------------------------------------- #
@router.get("", response_model=ReportArtifactListResponse, summary="List reports")
async def list_reports(
    report_type: str | None = None,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> ReportArtifactListResponse:
    items = await ReportService(db).list_reports(org.id, report_type)
    return ReportArtifactListResponse(items=items, total=len(items))


@router.post(
    "/cleanup-expired",
    summary="Delete expired report artifacts (rows + files) for this org",
)
async def cleanup_expired(
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> dict[str, object]:
    deleted = await cleanup_expired_reports(db, org.id)
    return {"deleted": deleted, "message": f"Deleted {deleted} expired report(s)."}


@router.post(
    "/preview",
    response_model=ReportPreviewResponse,
    summary="Preview a report's summary without saving",
)
async def preview_report(
    payload: ReportCreateRequest,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> ReportPreviewResponse:
    return await ReportService(db).preview_report(org.id, payload)


@router.post(
    "",
    response_model=ReportGenerateResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Generate a report artifact",
)
async def generate_report(
    payload: ReportCreateRequest,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> ReportGenerateResponse:
    return await ReportService(db).generate_report(org.id, payload)


# --------------------------------------------------------------------------- #
# Shared (token-gated, no org scoping — token must be unguessable).
# Declared before the dynamic /{report_id} routes so "shared" is never parsed
# as a report id.
# --------------------------------------------------------------------------- #
@router.get(
    "/shared/{share_token}",
    response_model=SharedReportResponse,
    summary="Public-style shared report metadata",
)
async def get_shared_report(
    share_token: str,
    db: AsyncSession = Depends(get_db),
) -> SharedReportResponse:
    artifact = await ReportService(db).get_shared_report(share_token)
    return SharedReportResponse(
        title=artifact.title,
        report_type=artifact.report_type,
        description=artifact.description,
        summary=artifact.summary or {},
        available_formats=sorted((artifact.formats or {}).keys()),
        created_at=artifact.created_at,
    )


@router.get(
    "/shared/{share_token}/download",
    summary="Download a shared report file",
)
async def download_shared_report(
    share_token: str,
    format: str = Query(..., description="json | csv | html | pdf | markdown"),
    db: AsyncSession = Depends(get_db),
) -> FileResponse:
    service = ReportService(db)
    artifact = await service.get_shared_report(share_token)
    content, content_type, filename = service.read_shared_format(artifact, format)
    return _file_response(content, content_type, filename)


# --------------------------------------------------------------------------- #
# Single report (org-scoped)
# --------------------------------------------------------------------------- #
@router.get(
    "/{report_id}",
    response_model=ReportGenerateResponse,
    summary="Get report metadata",
)
async def get_report(
    report_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> ReportGenerateResponse:
    artifact = await ReportService(db).get_report(org.id, report_id)
    return ReportGenerateResponse(artifact=artifact, errors={}, message="ok")


@router.delete(
    "/{report_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Delete a report and its files",
)
async def delete_report(
    report_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> Response:
    await ReportService(db).delete_report(org.id, report_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{report_id}/download", summary="Download a rendered report file")
async def download_report(
    report_id: uuid.UUID,
    format: str = Query(..., description="json | csv | html | pdf | markdown"),
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> FileResponse:
    content, content_type, filename = await ReportService(db).download_report(
        org.id, report_id, format
    )
    return _file_response(content, content_type, filename)


@router.post(
    "/{report_id}/share",
    response_model=ReportShareResponse,
    summary="Enable sharing and return a share link",
)
async def share_report(
    report_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_default_org),
) -> ReportShareResponse:
    service = ReportService(db)
    artifact = await service.make_shareable(org.id, report_id)
    token = artifact.share_token or ""
    return ReportShareResponse(
        artifact=service._to_response(artifact),
        share_token=token,
        share_url=share_url_for(token),
    )
