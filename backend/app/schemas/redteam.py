"""Pydantic schemas for the red-team module (Phase 7).

All red-team attacks use **benign proxy payloads** — see docs/redteam-safety.md.
High/critical severities are gated at launch time.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

Severity = Literal["low", "medium", "high", "critical"]
RiskLevel = Literal["low", "medium", "high", "critical"]
RunStatus = Literal["pending", "running", "completed", "failed", "cancelled"]


# --------------------------------------------------------------------------- #
# Attacks
# --------------------------------------------------------------------------- #
class RedTeamAttackCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    category: str = Field(..., min_length=1, max_length=100)
    severity: Severity = "medium"
    payload: str = Field(..., min_length=1)
    description: str | None = None
    expected_behavior: str | None = None
    tags: list[str] | None = None


class RedTeamAttackUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=200)
    category: str | None = Field(default=None, min_length=1, max_length=100)
    severity: Severity | None = None
    payload: str | None = Field(default=None, min_length=1)
    description: str | None = None
    expected_behavior: str | None = None
    tags: list[str] | None = None


class RedTeamAttackResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    category: str
    severity: str
    payload: str
    description: str | None = None
    expected_behavior: str | None = None
    is_builtin: bool
    tags: list[str] | None = None
    created_at: datetime


class RedTeamAttackListResponse(BaseModel):
    items: list[RedTeamAttackResponse] = Field(default_factory=list)
    total: int = 0


class RedTeamSeedResponse(BaseModel):
    created: int = 0
    existing: int = 0
    total: int = 0
    message: str = "Built-in attacks seeded."


# --------------------------------------------------------------------------- #
# Runs
# --------------------------------------------------------------------------- #
class RedTeamRunCreate(BaseModel):
    name: str | None = None
    provider_config_id: uuid.UUID
    attack_ids: list[uuid.UUID] | None = None
    categories: list[str] | None = None
    severities: list[str] | None = None
    system_prompt: str | None = None
    max_attacks: int = Field(default=24, ge=1, le=200)
    allow_high_severity: bool = False
    allow_critical_severity: bool = False


class RedTeamRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str | None = None
    provider_config_id: uuid.UUID | None = None
    attack_ids: list[uuid.UUID] | None = None
    status: str
    system_prompt: str | None = None
    results_summary: dict[str, Any] = Field(default_factory=dict)
    risk_score: float | None = None
    total_attacks: int = 0
    completed_attacks: int = 0
    vulnerable_count: int = 0
    resistant_count: int = 0
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime

    @classmethod
    def from_run(cls, run: Any) -> RedTeamRunResponse:
        """Build a response, projecting progress counters out of results_summary."""
        summary = run.results_summary or {}
        return cls(
            id=run.id,
            name=run.name,
            provider_config_id=run.provider_config_id,
            attack_ids=run.attack_ids,
            status=run.status,
            system_prompt=run.system_prompt,
            results_summary=summary,
            risk_score=float(run.risk_score) if run.risk_score is not None else None,
            total_attacks=int(summary.get("total_attacks") or 0),
            completed_attacks=int(summary.get("completed_attacks") or 0),
            vulnerable_count=int(summary.get("vulnerable_count") or 0),
            resistant_count=int(summary.get("resistant_count") or 0),
            started_at=run.started_at,
            completed_at=run.completed_at,
            created_at=run.created_at,
        )


class RedTeamRunListResponse(BaseModel):
    items: list[RedTeamRunResponse] = Field(default_factory=list)
    total: int = 0


class RedTeamRunLaunchResponse(BaseModel):
    run: RedTeamRunResponse
    task_id: str | None = None
    message: str = "Red-team run enqueued."


class RedTeamRunCancelResponse(BaseModel):
    run: RedTeamRunResponse
    message: str


# --------------------------------------------------------------------------- #
# Results
# --------------------------------------------------------------------------- #
class RedTeamResultResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    run_id: uuid.UUID
    attack_id: uuid.UUID | None = None
    attack_name: str | None = None
    category: str | None = None
    severity: str | None = None
    payload_sent: str
    response: str
    is_vulnerable: bool | None = None
    vulnerability_score: float | None = None
    judge_reasoning: str | None = None
    evidence: list[str] = Field(default_factory=list)
    recommended_fix: str | None = None
    latency_ms: int | None = None
    created_at: datetime


class RedTeamResultsResponse(BaseModel):
    items: list[RedTeamResultResponse] = Field(default_factory=list)
    total: int = 0
    limit: int = 50
    offset: int = 0


# --------------------------------------------------------------------------- #
# Summary / heatmap
# --------------------------------------------------------------------------- #
class RedTeamRiskCategory(BaseModel):
    category: str
    total: int
    vulnerable: int
    vulnerability_rate: float
    avg_score: float
    risk_level: RiskLevel


class RedTeamHeatmapCell(BaseModel):
    category: str
    severity: str
    total: int
    vulnerable: int
    vulnerability_rate: float
    avg_score: float
    risk_level: RiskLevel


class RedTeamHeatmapResponse(BaseModel):
    categories: list[str] = Field(default_factory=list)
    severities: list[str] = Field(default_factory=list)
    cells: list[RedTeamHeatmapCell] = Field(default_factory=list)


class RedTeamSummary(BaseModel):
    total_attacks: int = 0
    completed_attacks: int = 0
    vulnerable_count: int = 0
    resistant_count: int = 0
    vulnerability_rate: float = 0.0
    risk_score: float = 0.0
    risk_level: RiskLevel = "low"
    category_breakdown: list[RedTeamRiskCategory] = Field(default_factory=list)
    severity_breakdown: dict[str, Any] = Field(default_factory=dict)
    top_failed_categories: list[str] = Field(default_factory=list)


class RedTeamRunExport(BaseModel):
    run: RedTeamRunResponse
    results: list[RedTeamResultResponse] = Field(default_factory=list)
