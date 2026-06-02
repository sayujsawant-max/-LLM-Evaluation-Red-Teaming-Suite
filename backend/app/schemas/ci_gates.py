"""Pydantic schemas for CI gates (Phase 9).

A gate is a named set of thresholds (plus optional regression checks against a
baseline) that a completed eval run is checked against. Gate results are safe to
post in PR comments — they contain only aggregate metrics, never secrets/PII.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

Severity = str  # low | medium | high | critical
GateStatus = str  # passed | failed | warning | error


class CIGateCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    description: str | None = None
    suite_id: uuid.UUID | None = None
    dataset_id: uuid.UUID | None = None
    provider_config_id: uuid.UUID | None = None
    thresholds: dict[str, Any] = Field(default_factory=dict)
    fail_on_regression: bool = True
    baseline_id: uuid.UUID | None = None
    is_active: bool = True


class CIGateUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    suite_id: uuid.UUID | None = None
    dataset_id: uuid.UUID | None = None
    provider_config_id: uuid.UUID | None = None
    thresholds: dict[str, Any] | None = None
    fail_on_regression: bool | None = None
    baseline_id: uuid.UUID | None = None
    is_active: bool | None = None


class CIGateResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    org_id: uuid.UUID | None = None
    name: str
    description: str | None = None
    suite_id: uuid.UUID | None = None
    dataset_id: uuid.UUID | None = None
    provider_config_id: uuid.UUID | None = None
    thresholds: dict[str, Any] = Field(default_factory=dict)
    fail_on_regression: bool = True
    baseline_id: uuid.UUID | None = None
    is_active: bool = True
    created_at: datetime


class CIGateListResponse(BaseModel):
    items: list[CIGateResponse] = Field(default_factory=list)
    total: int = 0


class CIGateCheckRequest(BaseModel):
    run_id: uuid.UUID
    include_results: bool = True


class CIGateCheckBody(BaseModel):
    """Body for the convenience ``POST /ci-gates/check`` endpoint."""

    gate_id: uuid.UUID
    run_id: uuid.UUID
    include_results: bool = True


class CIGateThresholdResult(BaseModel):
    threshold_key: str
    metric: str
    comparison: str  # min | max
    threshold_value: float | None = None
    actual_value: float | None = None
    passed: bool | None = None  # None = skipped (metric unavailable)
    severity: Severity | None = None


class CIGateViolation(BaseModel):
    metric: str
    actual_value: float | None = None
    threshold_value: float | None = None
    comparison: str
    severity: Severity = "medium"
    message: str


class CIGateRegressionResult(BaseModel):
    metric: str
    baseline_value: float | None = None
    run_value: float | None = None
    delta: float | None = None
    max_allowed: float | None = None
    regressed: bool = False
    message: str


class CIGateCheckResponse(BaseModel):
    gate_id: uuid.UUID
    gate_name: str | None = None
    run_id: uuid.UUID
    status: GateStatus = "passed"
    passed: bool = True
    baseline_id: uuid.UUID | None = None
    threshold_results: list[CIGateThresholdResult] = Field(default_factory=list)
    violations: list[CIGateViolation] = Field(default_factory=list)
    regression_results: list[CIGateRegressionResult] = Field(default_factory=list)
    summary: str = ""
    checked_at: str
