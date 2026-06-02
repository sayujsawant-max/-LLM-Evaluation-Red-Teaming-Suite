"""Pydantic schemas for regression baselines (Phase 9)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class BaselineCreate(BaseModel):
    run_id: uuid.UUID
    name: str = Field(..., min_length=1, max_length=200)
    description: str | None = None


class BaselineResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    org_id: uuid.UUID | None = None
    run_id: uuid.UUID | None = None
    name: str
    pinned_scores: dict[str, Any] = Field(default_factory=dict)
    created_by: uuid.UUID | None = None
    created_at: datetime


class BaselineListResponse(BaseModel):
    items: list[BaselineResponse] = Field(default_factory=list)
    total: int = 0


class BaselineMetricDelta(BaseModel):
    metric: str
    baseline_value: float | None = None
    run_value: float | None = None
    delta: float | None = None
    delta_percent: float | None = None
    direction: str = "higher_is_better"  # higher_is_better | lower_is_better
    better: str = "unknown"  # baseline | run | tie | unknown
    regressed: bool = False


class BaselineCompareResponse(BaseModel):
    baseline_id: uuid.UUID
    baseline_name: str
    baseline_run_id: uuid.UUID | None = None
    run_id: uuid.UUID
    run_name: str | None = None
    metric_deltas: list[BaselineMetricDelta] = Field(default_factory=list)
    regressed_metrics: list[str] = Field(default_factory=list)
