"""Report generation service (Phase 11).

Ties the data collector, renderers, and report storage together: preview a
report's summary, render the requested formats to local files, persist a
``report_artifacts`` row, and support download / share / delete. A single
failing format (e.g. PDF when ReportLab is missing) is recorded in
``summary.errors`` and never blocks the others.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.errors import EvalForgeError, NotFoundError
from app.models import ReportArtifact
from app.schemas.reports import (
    ReportArtifactResponse,
    ReportCreateRequest,
    ReportGenerateResponse,
    ReportPreviewResponse,
    ReportType,
)
from app.services import report_storage
from app.services.report_data import ReportDataCollector
from app.services.report_renderers import (
    CONTENT_TYPES,
    EXTENSIONS,
    RENDERERS,
    ReportRenderUnavailable,
)

# Formats offered for every report type (markdown doubles as the CI scorecard).
ALL_FORMATS = ["html", "json", "csv", "pdf", "markdown"]


def share_url_for(token: str) -> str:
    """Relative, frontend-facing path for a shared report."""
    return f"/reports/shared/{token}"


class ReportError(EvalForgeError):
    status_code = 400
    code = "report_error"


class ReportService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.collector = ReportDataCollector(db)

    # ------------------------------------------------------------------ #
    # Data collection dispatch
    # ------------------------------------------------------------------ #
    async def _collect(
        self, org_id: uuid.UUID, request: ReportCreateRequest
    ) -> dict[str, Any]:
        rt = request.report_type
        if rt == ReportType.leaderboard:
            return await self.collector.collect_leaderboard_report(org_id)

        if rt == ReportType.ci_gate:
            if request.source_id is None:
                raise ReportError("A CI gate report requires source_id (the gate id).")
            return await self.collector.collect_ci_gate_report(
                org_id, request.source_id, request.run_id
            )

        if request.source_id is None:
            raise ReportError(
                f"A {rt.value} report requires source_id (the source item id)."
            )
        if rt == ReportType.eval_run:
            return await self.collector.collect_eval_run_report(
                org_id,
                request.source_id,
                include_raw_results=request.include_raw_results,
                failures_only=request.include_failures_only,
            )
        if rt == ReportType.redteam_run:
            return await self.collector.collect_redteam_run_report(
                org_id, request.source_id, include_raw_results=request.include_raw_results
            )
        if rt == ReportType.synthetic_generation:
            return await self.collector.collect_synthetic_generation_report(
                org_id, request.source_id
            )
        raise ReportError(f"Unsupported report type: {rt}")

    # ------------------------------------------------------------------ #
    # Preview
    # ------------------------------------------------------------------ #
    async def preview_report(
        self, org_id: uuid.UUID, request: ReportCreateRequest
    ) -> ReportPreviewResponse:
        data = await self._collect(org_id, request)
        return ReportPreviewResponse(
            report_type=data["report_type"],
            source_id=request.source_id,
            title=request.title or data["title"],
            summary=data.get("summary") or {},
            sections=[s.get("heading", "") for s in data.get("sections") or []],
            warnings=data.get("warnings") or [],
            available_formats=ALL_FORMATS,
        )

    # ------------------------------------------------------------------ #
    # Generate
    # ------------------------------------------------------------------ #
    async def generate_report(
        self, org_id: uuid.UUID, request: ReportCreateRequest
    ) -> ReportGenerateResponse:
        data = await self._collect(org_id, request)
        title = request.title or data["title"]

        # Dedupe requested formats, preserving order.
        requested: list[str] = []
        for fmt in request.formats:
            value = fmt.value if hasattr(fmt, "value") else str(fmt)
            if value not in requested:
                requested.append(value)
        if not requested:
            requested = ["html", "json"]

        artifact = ReportArtifact(
            org_id=org_id,
            report_type=data["report_type"],
            source_id=request.source_id,
            title=title,
            description=request.description or data.get("description"),
            formats={},
            summary={},
            storage_paths={},
            is_shareable=request.is_shareable,
        )
        self.db.add(artifact)
        await self.db.flush()  # assign artifact.id

        formats: dict[str, str] = {}
        storage_paths: dict[str, str] = {}
        errors: dict[str, str] = {}

        for fmt in requested:
            renderer = RENDERERS.get(fmt)
            if renderer is None:
                errors[fmt] = "Unknown format."
                continue
            try:
                content = renderer(data)
            except ReportRenderUnavailable as exc:
                errors[fmt] = str(exc)
                continue
            except Exception as exc:  # noqa: BLE001 - isolate per-format failures
                errors[fmt] = f"{type(exc).__name__}: {exc}"[:300]
                continue
            filename = report_storage.safe_report_filename(
                title, EXTENSIONS.get(fmt, fmt)
            )
            try:
                rel = report_storage.save_report_file(
                    org_id, artifact.id, filename, content
                )
            except report_storage.ReportStorageError as exc:
                errors[fmt] = str(exc)
                continue
            formats[fmt] = filename
            storage_paths[fmt] = rel

        if not formats:
            # Nothing rendered — roll back the artifact and fail clearly.
            await self.db.rollback()
            detail = "; ".join(f"{k}: {v}" for k, v in errors.items())
            raise ReportError(f"No report formats could be generated. {detail}")

        artifact.formats = formats
        artifact.storage_paths = storage_paths
        artifact.summary = {
            "metrics": data.get("summary") or {},
            "errors": errors,
            "report_type": data["report_type"],
        }
        if request.is_shareable and not artifact.share_token:
            artifact.share_token = report_storage.generate_share_token()
        await self.db.commit()
        await self.db.refresh(artifact)

        return ReportGenerateResponse(
            artifact=self._to_response(artifact),
            errors=errors,
            message="Report generated."
            + (f" ({len(errors)} format(s) skipped)" if errors else ""),
        )

    # ------------------------------------------------------------------ #
    # CRUD / download / share
    # ------------------------------------------------------------------ #
    async def list_reports(
        self, org_id: uuid.UUID, report_type: str | None = None
    ) -> list[ReportArtifactResponse]:
        query = select(ReportArtifact).where(ReportArtifact.org_id == org_id)
        if report_type:
            query = query.where(ReportArtifact.report_type == report_type)
        rows = (
            await self.db.scalars(query.order_by(ReportArtifact.created_at.desc()))
        ).all()
        return [self._to_response(a) for a in rows]

    async def _owned(self, org_id: uuid.UUID, report_id: uuid.UUID) -> ReportArtifact:
        artifact = await self.db.scalar(
            select(ReportArtifact).where(
                ReportArtifact.id == report_id, ReportArtifact.org_id == org_id
            )
        )
        if artifact is None:
            raise NotFoundError("Report not found.")
        return artifact

    async def get_report(
        self, org_id: uuid.UUID, report_id: uuid.UUID
    ) -> ReportArtifactResponse:
        return self._to_response(await self._owned(org_id, report_id))

    async def delete_report(self, org_id: uuid.UUID, report_id: uuid.UUID) -> None:
        artifact = await self._owned(org_id, report_id)
        report_storage.delete_report_files(artifact.storage_paths or {})
        await self.db.delete(artifact)
        await self.db.commit()

    async def download_report(
        self, org_id: uuid.UUID, report_id: uuid.UUID, fmt: str
    ) -> tuple[bytes, str, str]:
        artifact = await self._owned(org_id, report_id)
        return self._read_format(artifact, fmt)

    async def make_shareable(
        self, org_id: uuid.UUID, report_id: uuid.UUID
    ) -> ReportArtifact:
        artifact = await self._owned(org_id, report_id)
        artifact.is_shareable = True
        if not artifact.share_token:
            artifact.share_token = report_storage.generate_share_token()
        await self.db.commit()
        await self.db.refresh(artifact)
        return artifact

    async def get_shared_report(self, share_token: str) -> ReportArtifact:
        artifact = await self.db.scalar(
            select(ReportArtifact).where(ReportArtifact.share_token == share_token)
        )
        if artifact is None or not artifact.is_shareable:
            raise NotFoundError("Shared report not found.")
        return artifact

    def read_shared_format(
        self, artifact: ReportArtifact, fmt: str
    ) -> tuple[bytes, str, str]:
        if not artifact.is_shareable:
            raise NotFoundError("Shared report not found.")
        return self._read_format(artifact, fmt)

    # ------------------------------------------------------------------ #
    # Helpers
    # ------------------------------------------------------------------ #
    def _read_format(self, artifact: ReportArtifact, fmt: str) -> tuple[bytes, str, str]:
        paths = artifact.storage_paths or {}
        if fmt not in paths:
            available = ", ".join(sorted(paths)) or "none"
            raise ReportError(
                f"Format '{fmt}' is not available for this report (have: {available})."
            )
        content = report_storage.read_report_file(paths[fmt])
        content_type = CONTENT_TYPES.get(fmt, "application/octet-stream")
        download_name = report_storage.safe_report_filename(
            artifact.title, EXTENSIONS.get(fmt, fmt)
        )
        return content, content_type, download_name

    def _to_response(self, artifact: ReportArtifact) -> ReportArtifactResponse:
        share_url = (
            share_url_for(artifact.share_token)
            if artifact.is_shareable and artifact.share_token
            else None
        )
        return ReportArtifactResponse.from_model(artifact, share_url=share_url)
