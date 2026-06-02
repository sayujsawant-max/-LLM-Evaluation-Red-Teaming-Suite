"""Pydantic schemas for Reports & Exports (Phase 11).

Reports are generated on demand for eval runs, red-team runs, synthetic
generation jobs, CI gate checks, and the analytics leaderboard. Rendered files
(HTML/JSON/CSV/PDF) live in local storage; the API exposes only metadata, a
small summary snapshot, and download/share endpoints — never raw filesystem
paths, provider keys, or unmasked PII.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ReportType(str, Enum):
    eval_run = "eval_run"
    redteam_run = "redteam_run"
    synthetic_generation = "synthetic_generation"
    ci_gate = "ci_gate"
    leaderboard = "leaderboard"


class ReportFormat(str, Enum):
    json = "json"
    csv = "csv"
    html = "html"
    pdf = "pdf"
    markdown = "markdown"


# Formats offered per report type (markdown is reserved for CI gate scorecards).
DEFAULT_FORMATS: list[ReportFormat] = [ReportFormat.html, ReportFormat.json]


# --------------------------------------------------------------------------- #
# Requests
# --------------------------------------------------------------------------- #
class ReportCreateRequest(BaseModel):
    report_type: ReportType
    source_id: uuid.UUID | None = None
    # For ci_gate reports: an optional completed eval run to check the gate against.
    run_id: uuid.UUID | None = None
    title: str | None = Field(default=None, max_length=200)
    description: str | None = None
    formats: list[ReportFormat] = Field(default_factory=lambda: list(DEFAULT_FORMATS))
    include_raw_results: bool = False
    include_failures_only: bool = False
    is_shareable: bool = False


# --------------------------------------------------------------------------- #
# Responses
# --------------------------------------------------------------------------- #
class ReportArtifactResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    report_type: str
    source_id: uuid.UUID | None = None
    title: str
    description: str | None = None
    formats: dict[str, str] = Field(default_factory=dict)
    summary: dict[str, Any] = Field(default_factory=dict)
    is_shareable: bool = False
    share_url: str | None = None
    created_at: datetime
    expires_at: datetime | None = None

    @classmethod
    def from_model(
        cls, artifact: Any, share_url: str | None = None
    ) -> ReportArtifactResponse:
        return cls(
            id=artifact.id,
            report_type=artifact.report_type,
            source_id=artifact.source_id,
            title=artifact.title,
            description=artifact.description,
            formats=artifact.formats or {},
            summary=artifact.summary or {},
            is_shareable=artifact.is_shareable,
            share_url=share_url,
            created_at=artifact.created_at,
            expires_at=artifact.expires_at,
        )


class ReportArtifactListResponse(BaseModel):
    items: list[ReportArtifactResponse] = Field(default_factory=list)
    total: int = 0


class ReportPreviewResponse(BaseModel):
    report_type: str
    source_id: uuid.UUID | None = None
    title: str
    summary: dict[str, Any] = Field(default_factory=dict)
    sections: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    available_formats: list[str] = Field(default_factory=list)


class ReportGenerateResponse(BaseModel):
    artifact: ReportArtifactResponse
    errors: dict[str, str] = Field(default_factory=dict)
    message: str = "Report generated."


class ReportDownloadResponse(BaseModel):
    """Used for shared-report metadata responses (the file itself is streamed)."""

    report_type: str
    title: str
    available_formats: list[str] = Field(default_factory=list)


class ReportShareResponse(BaseModel):
    artifact: ReportArtifactResponse
    share_token: str
    share_url: str
    message: str = "Report is now shareable."


class SharedReportResponse(BaseModel):
    title: str
    report_type: str
    description: str | None = None
    summary: dict[str, Any] = Field(default_factory=dict)
    available_formats: list[str] = Field(default_factory=list)
    created_at: datetime
