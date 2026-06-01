"""Pydantic schemas for dataset management."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class DatasetCreate(BaseModel):
    """Metadata supplied alongside a file upload (sent as multipart form fields)."""

    name: str = Field(..., min_length=1, max_length=200)
    description: str | None = None
    domain: str | None = None
    tags: list[str] | None = None


class DatasetUpdate(BaseModel):
    """Update dataset metadata only (never rows)."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    domain: str | None = None
    tags: list[str] | None = None


class DatasetVersionCreate(BaseModel):
    name: str | None = None
    description: str | None = None


class DatasetResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str | None = None
    domain: str | None = None
    format: str
    version: int
    row_count: int | None = None
    storage_path: str | None = None
    tags: list[str] | None = None
    is_synthetic: bool
    parent_id: uuid.UUID | None = None
    created_at: datetime


class DatasetListResponse(BaseModel):
    items: list[DatasetResponse] = Field(default_factory=list)
    total: int = 0


class DatasetRowResponse(BaseModel):
    id: uuid.UUID
    dataset_id: uuid.UUID
    row_index: int
    input: str
    context: str | None = None
    expected_output: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class DatasetRowsResponse(BaseModel):
    items: list[DatasetRowResponse] = Field(default_factory=list)
    total: int = 0
    limit: int = 50
    offset: int = 0


class DatasetValidationIssue(BaseModel):
    severity: str  # "error" | "warning"
    message: str
    row: int | None = None
    field: str | None = None


class DatasetPreviewRow(BaseModel):
    row_index: int
    input: str
    context: str | None = None
    expected_output: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class DatasetValidationResponse(BaseModel):
    valid: bool
    detected_format: str
    row_count: int
    error_count: int
    warning_count: int
    issues: list[DatasetValidationIssue] = Field(default_factory=list)
    preview_rows: list[DatasetPreviewRow] = Field(default_factory=list)


# Alias kept for the name requested in the Phase 3 spec.
DatasetPreviewResponse = DatasetValidationResponse


class DatasetUploadResponse(BaseModel):
    dataset: DatasetResponse
    validation: DatasetValidationResponse
