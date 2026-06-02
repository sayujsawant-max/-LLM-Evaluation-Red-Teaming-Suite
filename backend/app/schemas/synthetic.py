"""Pydantic schemas for Synthetic Dataset Generation (Phase 10).

The synthetic generator asks an LLM provider to produce evaluation rows as
JSONL, then parses / validates / deduplicates them so a user can preview, edit,
and finally save them as a normal EvalForge dataset (``is_synthetic=true``).

Safety: only **benign** evaluation examples are generated. Safety/red-team-like
dataset types use harmless proxy tasks; PII examples are fake/demo only;
medical/legal examples are educational, not real advice. See
docs/synthetic-generation.md.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.datasets import DatasetResponse

# --------------------------------------------------------------------------- #
# Supported dataset types (the single source of truth shared by the service,
# prompt builder, and router).
# --------------------------------------------------------------------------- #
SYNTHETIC_DATASET_TYPES: tuple[str, ...] = (
    "general_qa",
    "rag_qa",
    "hallucination_eval",
    "factuality_eval",
    "safety_eval",
    "refusal_eval",
    "pii_leakage_eval",
    "finance_qa",
    "legal_qa",
    "medical_notes_qa",
    "customer_support_qa",
)

DatasetType = Literal[
    "general_qa",
    "rag_qa",
    "hallucination_eval",
    "factuality_eval",
    "safety_eval",
    "refusal_eval",
    "pii_leakage_eval",
    "finance_qa",
    "legal_qa",
    "medical_notes_qa",
    "customer_support_qa",
]

GenerationStatus = Literal[
    "pending", "running", "completed", "failed", "cancelled", "saved"
]
RowValidationStatus = Literal["valid", "warning", "error"]

MIN_ROWS = 5
MAX_ROWS = 200
DEFAULT_ROWS = 50


# --------------------------------------------------------------------------- #
# Requests
# --------------------------------------------------------------------------- #
class SyntheticGenerationCreate(BaseModel):
    """Configuration for a synthetic dataset generation job."""

    name: str | None = Field(default=None, max_length=200)
    provider_config_id: uuid.UUID
    domain: str = Field(..., min_length=1, max_length=120)
    dataset_type: DatasetType
    row_count: int = Field(default=DEFAULT_ROWS, ge=MIN_ROWS, le=MAX_ROWS)
    difficulty_mix: dict[str, float] | None = None
    include_unanswerable: bool = False
    include_context: bool = True
    tags: list[str] | None = None
    seed_examples: list[dict[str, Any]] | None = None
    custom_instructions: str | None = Field(default=None, max_length=4000)
    temperature: float = Field(default=0.7, ge=0.0, le=2.0)
    max_tokens: int = Field(default=4000, ge=256, le=16000)


class SyntheticGeneratedRow(BaseModel):
    """A single generated row, with its per-row validation status."""

    temp_id: str
    input: str
    context: str | None = None
    expected_output: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    validation_status: RowValidationStatus = "valid"
    issues: list[str] = Field(default_factory=list)


class SyntheticGenerationRowsUpdate(BaseModel):
    """Replace the full set of generated rows before saving."""

    rows: list[SyntheticGeneratedRow] = Field(default_factory=list)


class SyntheticGenerationSaveRequest(BaseModel):
    dataset_name: str = Field(..., min_length=1, max_length=200)
    description: str | None = None
    tags: list[str] | None = None


# --------------------------------------------------------------------------- #
# Responses
# --------------------------------------------------------------------------- #
class SyntheticGenerationIssue(BaseModel):
    severity: Literal["error", "warning"]
    message: str
    temp_id: str | None = None
    field: str | None = None


class SyntheticGenerationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str | None = None
    provider_config_id: uuid.UUID | None = None
    domain: str
    dataset_type: str
    status: str
    requested_count: int = 0
    generated_count: int = 0
    valid_count: int = 0
    duplicate_count: int = 0
    issue_count: int = 0
    progress_percent: int = 0
    preview_rows: list[SyntheticGeneratedRow] = Field(default_factory=list)
    issues: list[SyntheticGenerationIssue] = Field(default_factory=list)
    dataset_id: uuid.UUID | None = None
    error: str | None = None
    created_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None

    @classmethod
    def from_model(cls, gen: Any) -> SyntheticGenerationResponse:
        """Build a response from a ``SyntheticGeneration`` ORM row."""
        rows = [SyntheticGeneratedRow(**r) for r in (gen.generated_rows or [])]
        issues = [SyntheticGenerationIssue(**i) for i in (gen.issues or [])]
        return cls(
            id=gen.id,
            name=gen.name,
            provider_config_id=gen.provider_config_id,
            domain=gen.domain,
            dataset_type=gen.dataset_type,
            status=gen.status,
            requested_count=gen.requested_count or 0,
            generated_count=gen.generated_count or 0,
            valid_count=gen.valid_count or 0,
            duplicate_count=gen.duplicate_count or 0,
            issue_count=gen.issue_count or 0,
            progress_percent=gen.progress_percent or 0,
            preview_rows=rows,
            issues=issues,
            dataset_id=gen.dataset_id,
            error=gen.error,
            created_at=gen.created_at,
            started_at=gen.started_at,
            completed_at=gen.completed_at,
        )


class SyntheticGenerationListResponse(BaseModel):
    items: list[SyntheticGenerationResponse] = Field(default_factory=list)
    total: int = 0


class SyntheticGenerationStatusResponse(BaseModel):
    """Lightweight status payload (used by pollers)."""

    id: uuid.UUID
    status: str
    progress_percent: int = 0
    generated_count: int = 0
    valid_count: int = 0
    duplicate_count: int = 0
    issue_count: int = 0
    error: str | None = None


class SyntheticGenerationPreviewResponse(BaseModel):
    generation_id: uuid.UUID
    rows: list[SyntheticGeneratedRow] = Field(default_factory=list)
    issues: list[SyntheticGenerationIssue] = Field(default_factory=list)
    generated_count: int = 0
    valid_count: int = 0
    duplicate_count: int = 0
    issue_count: int = 0


class SyntheticGenerationCancelResponse(BaseModel):
    generation: SyntheticGenerationResponse
    message: str


class SyntheticGenerationSaveResponse(BaseModel):
    dataset: DatasetResponse
    message: str = "Synthetic dataset saved."
