"""Pydantic schemas for evaluation runs and per-row results."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class EvalRunCreate(BaseModel):
    name: str | None = None
    suite_id: uuid.UUID
    dataset_id: uuid.UUID
    provider_config_id: uuid.UUID
    triggered_by: str = "ui"  # ui | cli | ci


class EvalRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str | None = None
    status: str
    suite_id: uuid.UUID | None = None
    dataset_id: uuid.UUID | None = None
    provider_config_id: uuid.UUID | None = None
    triggered_by: str
    total_rows: int | None = None
    completed_rows: int
    failed_rows: int
    aggregate_scores: dict[str, Any] = Field(default_factory=dict)
    cost_usd: Decimal | None = None
    total_tokens: int | None = None
    avg_latency_ms: int | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime


class EvalRunListResponse(BaseModel):
    items: list[EvalRunResponse] = Field(default_factory=list)
    total: int = 0


class EvalRunLaunchResponse(BaseModel):
    run: EvalRunResponse
    task_id: str | None = None
    message: str = "Eval run enqueued."


class EvalRunCancelResponse(BaseModel):
    run: EvalRunResponse
    message: str


class EvalResultResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    run_id: uuid.UUID
    row_index: int
    input: str
    context: str | None = None
    expected_output: str | None = None
    actual_output: str
    scores: dict[str, Any] = Field(default_factory=dict)
    pass_fail: dict[str, Any] = Field(default_factory=dict)
    latency_ms: int | None = None
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    cost_usd: Decimal | None = None
    flagged: bool
    review_status: str
    created_at: datetime


class EvalResultsResponse(BaseModel):
    items: list[EvalResultResponse] = Field(default_factory=list)
    total: int = 0
    limit: int = 50
    offset: int = 0


class EvalRunExport(BaseModel):
    run: EvalRunResponse
    results: list[EvalResultResponse] = Field(default_factory=list)


# --------------------------------------------------------------------------- #
# Failure explorer (Phase 6)
# --------------------------------------------------------------------------- #
class EvalFailureItem(BaseModel):
    """A single flagged/failed row, projected for the failure explorer."""

    result_id: uuid.UUID
    row_index: int
    severity: str  # critical | high | medium | low
    input: str
    context_preview: str | None = None
    expected_output_preview: str | None = None
    actual_output_preview: str
    failed_metrics: list[str] = Field(default_factory=list)
    scores: dict[str, Any] = Field(default_factory=dict)
    reasons: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class EvalFailuresSummary(BaseModel):
    total_flagged: int = 0
    critical: int = 0
    high: int = 0
    medium: int = 0
    low: int = 0
    pii_failures: int = 0
    rag_faithfulness_failures: int = 0


class EvalFailuresResponse(BaseModel):
    items: list[EvalFailureItem] = Field(default_factory=list)
    total: int = 0
    limit: int = 50
    offset: int = 0
    summary: EvalFailuresSummary = Field(default_factory=EvalFailuresSummary)
