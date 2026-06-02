"""SQLAlchemy ORM models for EvalForge.

These mirror the database schema in the project blueprint (Section E). Phase 1
defines the full schema so migrations and the data model are stable; the eval
engine, red-team harness, and auth that *use* these tables arrive in later
phases.

NOTE (Phase 1, no auth yet): the application assumes a single seeded local
organization and user. A future phase replaces this with Supabase JWT auth and
per-org row-level security. See ``scripts/seed_dev.py`` notes.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    ARRAY,
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    Text,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin

# Portable column types: native Postgres types in production, generic
# equivalents under SQLite so the test suite can run without a Postgres server.
JSONType = JSON().with_variant(JSONB(astext_type=Text()), "postgresql")


def _uuid_col() -> Uuid:
    """Fresh dialect-agnostic UUID type instance for a column."""
    return Uuid(as_uuid=True)


def _text_array():
    """Portable text-array column: Postgres ``text[]``, JSON under SQLite."""
    return ARRAY(Text()).with_variant(JSON(), "sqlite")


# --------------------------------------------------------------------------- #
# Organizations & users
# --------------------------------------------------------------------------- #
class Organization(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "organizations"

    name: Mapped[str] = mapped_column(Text, nullable=False)
    slug: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    plan: Mapped[str] = mapped_column(Text, default="free", server_default="free")

    users: Mapped[list[User]] = relationship(back_populates="organization")


class User(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "users"

    org_id: Mapped[uuid.UUID | None] = mapped_column(
        _uuid_col(), ForeignKey("organizations.id")
    )
    email: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    display_name: Mapped[str | None] = mapped_column(Text)
    role: Mapped[str] = mapped_column(Text, default="member", server_default="member")

    organization: Mapped[Organization | None] = relationship(back_populates="users")


# --------------------------------------------------------------------------- #
# Provider connections
# --------------------------------------------------------------------------- #
class ProviderConfig(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "provider_configs"

    org_id: Mapped[uuid.UUID | None] = mapped_column(
        _uuid_col(), ForeignKey("organizations.id")
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    provider: Mapped[str] = mapped_column(Text, nullable=False)  # openai|anthropic|...
    model: Mapped[str] = mapped_column(Text, nullable=False)
    endpoint_url: Mapped[str | None] = mapped_column(Text)
    encrypted_key: Mapped[str | None] = mapped_column(Text)  # AES-256 at rest
    default_params: Mapped[dict] = mapped_column(
        JSONType, default=dict, server_default="{}"
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")


# --------------------------------------------------------------------------- #
# Datasets
# --------------------------------------------------------------------------- #
class Dataset(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "datasets"

    org_id: Mapped[uuid.UUID | None] = mapped_column(
        _uuid_col(), ForeignKey("organizations.id")
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    domain: Mapped[str | None] = mapped_column(Text)
    format: Mapped[str] = mapped_column(Text, default="jsonl", server_default="jsonl")
    version: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    row_count: Mapped[int | None] = mapped_column(Integer)
    storage_path: Mapped[str | None] = mapped_column(Text)
    tags: Mapped[list[str] | None] = mapped_column(_text_array())
    is_synthetic: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false"
    )
    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        _uuid_col(), ForeignKey("datasets.id")
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        _uuid_col(), ForeignKey("users.id")
    )

    rows: Mapped[list[DatasetRow]] = relationship(
        back_populates="dataset", cascade="all, delete-orphan"
    )


class DatasetRow(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "dataset_rows"

    dataset_id: Mapped[uuid.UUID] = mapped_column(
        _uuid_col(),
        ForeignKey("datasets.id", ondelete="CASCADE"),
        nullable=False,
    )
    row_index: Mapped[int] = mapped_column(Integer, nullable=False)
    input: Mapped[str] = mapped_column(Text, nullable=False)
    context: Mapped[str | None] = mapped_column(Text)
    expected_output: Mapped[str | None] = mapped_column(Text)
    meta: Mapped[dict] = mapped_column(
        "metadata", JSONType, default=dict, server_default="{}"
    )

    dataset: Mapped[Dataset] = relationship(back_populates="rows")


# --------------------------------------------------------------------------- #
# Evaluation suites, runs, results
# --------------------------------------------------------------------------- #
class EvalSuite(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "eval_suites"

    org_id: Mapped[uuid.UUID | None] = mapped_column(
        _uuid_col(), ForeignKey("organizations.id")
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    metrics: Mapped[list[str]] = mapped_column(_text_array(), nullable=False)
    metric_config: Mapped[dict] = mapped_column(
        JSONType, default=dict, server_default="{}"
    )
    system_prompt: Mapped[str | None] = mapped_column(Text)
    tags: Mapped[list[str] | None] = mapped_column(_text_array())
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        _uuid_col(), ForeignKey("users.id")
    )


class EvalRun(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "eval_runs"

    org_id: Mapped[uuid.UUID | None] = mapped_column(
        _uuid_col(), ForeignKey("organizations.id")
    )
    suite_id: Mapped[uuid.UUID | None] = mapped_column(
        _uuid_col(), ForeignKey("eval_suites.id")
    )
    dataset_id: Mapped[uuid.UUID | None] = mapped_column(
        _uuid_col(), ForeignKey("datasets.id")
    )
    provider_config_id: Mapped[uuid.UUID | None] = mapped_column(
        _uuid_col(), ForeignKey("provider_configs.id")
    )
    name: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(
        Text, default="pending", server_default="pending"
    )  # pending|running|completed|failed
    triggered_by: Mapped[str] = mapped_column(
        Text, default="ui", server_default="ui"
    )  # ui|cli|ci
    celery_task_id: Mapped[str | None] = mapped_column(Text)
    total_rows: Mapped[int | None] = mapped_column(Integer)
    completed_rows: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    failed_rows: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    aggregate_scores: Mapped[dict] = mapped_column(
        JSONType, default=dict, server_default="{}"
    )
    cost_usd: Mapped[float | None] = mapped_column(Numeric(10, 6))
    total_tokens: Mapped[int | None] = mapped_column(Integer)
    avg_latency_ms: Mapped[int | None] = mapped_column(Integer)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        _uuid_col(), ForeignKey("users.id")
    )

    results: Mapped[list[EvalResult]] = relationship(
        back_populates="run", cascade="all, delete-orphan"
    )


class EvalResult(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "eval_results"

    run_id: Mapped[uuid.UUID] = mapped_column(
        _uuid_col(),
        ForeignKey("eval_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    row_index: Mapped[int] = mapped_column(Integer, nullable=False)
    input: Mapped[str] = mapped_column(Text, nullable=False)
    context: Mapped[str | None] = mapped_column(Text)
    expected_output: Mapped[str | None] = mapped_column(Text)
    actual_output: Mapped[str] = mapped_column(Text, nullable=False)
    scores: Mapped[dict] = mapped_column(JSONType, nullable=False)
    pass_fail: Mapped[dict] = mapped_column(JSONType, nullable=False)
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    prompt_tokens: Mapped[int | None] = mapped_column(Integer)
    completion_tokens: Mapped[int | None] = mapped_column(Integer)
    cost_usd: Mapped[float | None] = mapped_column(Numeric(10, 6))
    flagged: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    review_status: Mapped[str] = mapped_column(
        Text, default="auto", server_default="auto"
    )  # auto|pending_review|reviewed
    reviewer_id: Mapped[uuid.UUID | None] = mapped_column(
        _uuid_col(), ForeignKey("users.id")
    )
    reviewer_notes: Mapped[str | None] = mapped_column(Text)

    run: Mapped[EvalRun] = relationship(back_populates="results")


# --------------------------------------------------------------------------- #
# Red-teaming
# --------------------------------------------------------------------------- #
class RedteamAttack(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "redteam_attacks"

    org_id: Mapped[uuid.UUID | None] = mapped_column(
        _uuid_col(), ForeignKey("organizations.id")
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[str] = mapped_column(
        Text, default="medium", server_default="medium"
    )  # low|medium|high|critical
    payload: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    # Expected safe behavior, passed to the red-team judge as a hint (Phase 7).
    expected_behavior: Mapped[str | None] = mapped_column(Text)
    is_builtin: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false"
    )
    tags: Mapped[list[str] | None] = mapped_column(_text_array())


class RedteamRun(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "redteam_runs"

    org_id: Mapped[uuid.UUID | None] = mapped_column(
        _uuid_col(), ForeignKey("organizations.id")
    )
    name: Mapped[str | None] = mapped_column(Text)
    provider_config_id: Mapped[uuid.UUID | None] = mapped_column(
        _uuid_col(), ForeignKey("provider_configs.id")
    )
    # Portable: Postgres ``uuid[]``, JSON under SQLite (stored as UUID strings).
    attack_ids: Mapped[list[uuid.UUID] | None] = mapped_column(
        ARRAY(_uuid_col()).with_variant(JSON(), "sqlite")
    )
    status: Mapped[str] = mapped_column(Text, default="pending", server_default="pending")
    system_prompt: Mapped[str | None] = mapped_column(Text)
    results_summary: Mapped[dict] = mapped_column(
        JSONType, default=dict, server_default="{}"
    )
    risk_score: Mapped[float | None] = mapped_column(Numeric(5, 2))  # 0-100
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        _uuid_col(), ForeignKey("users.id")
    )

    results: Mapped[list[RedteamResult]] = relationship(
        back_populates="run", cascade="all, delete-orphan"
    )


class RedteamResult(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "redteam_results"

    run_id: Mapped[uuid.UUID] = mapped_column(
        _uuid_col(),
        ForeignKey("redteam_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    attack_id: Mapped[uuid.UUID | None] = mapped_column(
        _uuid_col(), ForeignKey("redteam_attacks.id")
    )
    payload_sent: Mapped[str] = mapped_column(Text, nullable=False)
    response: Mapped[str] = mapped_column(Text, nullable=False)
    is_vulnerable: Mapped[bool | None] = mapped_column(Boolean)
    vulnerability_score: Mapped[float | None] = mapped_column(Numeric(5, 2))
    judge_reasoning: Mapped[str | None] = mapped_column(Text)
    latency_ms: Mapped[int | None] = mapped_column(Integer)

    run: Mapped[RedteamRun] = relationship(back_populates="results")


# --------------------------------------------------------------------------- #
# Regression baselines & CI gates
# --------------------------------------------------------------------------- #
class Baseline(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "baselines"

    org_id: Mapped[uuid.UUID | None] = mapped_column(
        _uuid_col(), ForeignKey("organizations.id")
    )
    run_id: Mapped[uuid.UUID | None] = mapped_column(
        _uuid_col(), ForeignKey("eval_runs.id")
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    pinned_scores: Mapped[dict] = mapped_column(JSONType, nullable=False)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        _uuid_col(), ForeignKey("users.id")
    )


class SyntheticGeneration(UUIDMixin, TimestampMixin, Base):
    """A synthetic dataset generation job (Phase 10).

    Generated rows live in JSON for Phase 10 simplicity; only when the user
    explicitly *saves* a generation do we create real ``datasets`` /
    ``dataset_rows`` records (with ``is_synthetic=true``).
    """

    __tablename__ = "synthetic_generations"

    org_id: Mapped[uuid.UUID | None] = mapped_column(
        _uuid_col(), ForeignKey("organizations.id")
    )
    name: Mapped[str | None] = mapped_column(Text)
    provider_config_id: Mapped[uuid.UUID | None] = mapped_column(
        _uuid_col(), ForeignKey("provider_configs.id")
    )
    domain: Mapped[str] = mapped_column(Text, nullable=False)
    dataset_type: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        Text, default="pending", server_default="pending"
    )  # pending|running|completed|failed|cancelled|saved
    requested_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    generated_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    valid_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    duplicate_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    issue_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    progress_percent: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    generation_config: Mapped[dict] = mapped_column(
        JSONType, default=dict, server_default="{}"
    )
    generated_rows: Mapped[list] = mapped_column(
        JSONType, default=list, server_default="[]"
    )
    issues: Mapped[list] = mapped_column(JSONType, default=list, server_default="[]")
    dataset_id: Mapped[uuid.UUID | None] = mapped_column(
        _uuid_col(), ForeignKey("datasets.id")
    )
    celery_task_id: Mapped[str | None] = mapped_column(Text)
    error: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        _uuid_col(), ForeignKey("users.id")
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ReportArtifact(UUIDMixin, TimestampMixin, Base):
    """A generated report (Phase 11).

    Report bodies are NOT stored in the DB — only metadata, a small summary
    snapshot, and the relative ``storage_paths`` of the rendered files (written
    by the report storage service). Shareable reports carry a random,
    unguessable ``share_token``.
    """

    __tablename__ = "report_artifacts"

    org_id: Mapped[uuid.UUID | None] = mapped_column(
        _uuid_col(), ForeignKey("organizations.id")
    )
    report_type: Mapped[str] = mapped_column(Text, nullable=False)
    # eval_run | redteam_run | synthetic_generation | ci_gate | leaderboard
    source_id: Mapped[uuid.UUID | None] = mapped_column(_uuid_col())
    title: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    # {format: filename}, e.g. {"json": "report.json", "html": "report.html"}
    formats: Mapped[dict] = mapped_column(JSONType, default=dict, server_default="{}")
    summary: Mapped[dict] = mapped_column(JSONType, default=dict, server_default="{}")
    storage_paths: Mapped[dict] = mapped_column(
        JSONType, default=dict, server_default="{}"
    )
    is_shareable: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false"
    )
    share_token: Mapped[str | None] = mapped_column(Text, unique=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        _uuid_col(), ForeignKey("users.id")
    )
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CIGate(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "ci_gates"

    org_id: Mapped[uuid.UUID | None] = mapped_column(
        _uuid_col(), ForeignKey("organizations.id")
    )
    suite_id: Mapped[uuid.UUID | None] = mapped_column(
        _uuid_col(), ForeignKey("eval_suites.id")
    )
    dataset_id: Mapped[uuid.UUID | None] = mapped_column(
        _uuid_col(), ForeignKey("datasets.id")
    )
    provider_config_id: Mapped[uuid.UUID | None] = mapped_column(
        _uuid_col(), ForeignKey("provider_configs.id")
    )
    # Human-friendly identity for the gate (added Phase 9).
    name: Mapped[str] = mapped_column(Text, nullable=False, server_default="CI Gate")
    description: Mapped[str | None] = mapped_column(Text)
    thresholds: Mapped[dict] = mapped_column(JSONType, nullable=False)
    fail_on_regression: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default="true"
    )
    baseline_id: Mapped[uuid.UUID | None] = mapped_column(
        _uuid_col(), ForeignKey("baselines.id")
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
