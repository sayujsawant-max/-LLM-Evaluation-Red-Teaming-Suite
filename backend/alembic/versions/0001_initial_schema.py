"""initial schema

Creates the full EvalForge schema (13 tables + indexes) from the project
blueprint. UUID primary keys use Postgres ``gen_random_uuid()`` (built-in on
PostgreSQL 13+).

Revision ID: 0001_initial
Revises:
Create Date: 2026-06-01

"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UUID = postgresql.UUID(as_uuid=True)
JSONB = postgresql.JSONB(astext_type=sa.Text())


def _id() -> sa.Column:
    return sa.Column(
        "id", UUID, primary_key=True, server_default=sa.text("gen_random_uuid()")
    )


def _created_at() -> sa.Column:
    return sa.Column(
        "created_at",
        sa.DateTime(timezone=True),
        server_default=sa.text("now()"),
        nullable=False,
    )


def upgrade() -> None:
    op.create_table(
        "organizations",
        _id(),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("slug", sa.Text(), nullable=False, unique=True),
        sa.Column("plan", sa.Text(), server_default="free"),
        _created_at(),
    )

    op.create_table(
        "users",
        _id(),
        sa.Column("org_id", UUID, sa.ForeignKey("organizations.id")),
        sa.Column("email", sa.Text(), nullable=False, unique=True),
        sa.Column("display_name", sa.Text()),
        sa.Column("role", sa.Text(), server_default="member"),
        _created_at(),
    )

    op.create_table(
        "provider_configs",
        _id(),
        sa.Column("org_id", UUID, sa.ForeignKey("organizations.id")),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("provider", sa.Text(), nullable=False),
        sa.Column("model", sa.Text(), nullable=False),
        sa.Column("endpoint_url", sa.Text()),
        sa.Column("encrypted_key", sa.Text()),
        sa.Column("default_params", JSONB, server_default="{}"),
        sa.Column("is_active", sa.Boolean(), server_default="true"),
        _created_at(),
    )

    op.create_table(
        "datasets",
        _id(),
        sa.Column("org_id", UUID, sa.ForeignKey("organizations.id")),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("domain", sa.Text()),
        sa.Column("format", sa.Text(), server_default="jsonl"),
        sa.Column("version", sa.Integer(), server_default="1"),
        sa.Column("row_count", sa.Integer()),
        sa.Column("storage_path", sa.Text()),
        sa.Column("tags", postgresql.ARRAY(sa.Text())),
        sa.Column("is_synthetic", sa.Boolean(), server_default="false"),
        sa.Column("parent_id", UUID, sa.ForeignKey("datasets.id")),
        sa.Column("created_by", UUID, sa.ForeignKey("users.id")),
        _created_at(),
    )

    op.create_table(
        "dataset_rows",
        _id(),
        sa.Column(
            "dataset_id",
            UUID,
            sa.ForeignKey("datasets.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("row_index", sa.Integer(), nullable=False),
        sa.Column("input", sa.Text(), nullable=False),
        sa.Column("context", sa.Text()),
        sa.Column("expected_output", sa.Text()),
        sa.Column("metadata", JSONB, server_default="{}"),
        _created_at(),
    )

    op.create_table(
        "eval_suites",
        _id(),
        sa.Column("org_id", UUID, sa.ForeignKey("organizations.id")),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("metrics", postgresql.ARRAY(sa.Text()), nullable=False),
        sa.Column("metric_config", JSONB, server_default="{}"),
        sa.Column("system_prompt", sa.Text()),
        sa.Column("tags", postgresql.ARRAY(sa.Text())),
        sa.Column("created_by", UUID, sa.ForeignKey("users.id")),
        _created_at(),
    )

    op.create_table(
        "eval_runs",
        _id(),
        sa.Column("org_id", UUID, sa.ForeignKey("organizations.id")),
        sa.Column("suite_id", UUID, sa.ForeignKey("eval_suites.id")),
        sa.Column("dataset_id", UUID, sa.ForeignKey("datasets.id")),
        sa.Column(
            "provider_config_id", UUID, sa.ForeignKey("provider_configs.id")
        ),
        sa.Column("name", sa.Text()),
        sa.Column("status", sa.Text(), server_default="pending"),
        sa.Column("triggered_by", sa.Text(), server_default="ui"),
        sa.Column("celery_task_id", sa.Text()),
        sa.Column("total_rows", sa.Integer()),
        sa.Column("completed_rows", sa.Integer(), server_default="0"),
        sa.Column("failed_rows", sa.Integer(), server_default="0"),
        sa.Column("aggregate_scores", JSONB, server_default="{}"),
        sa.Column("cost_usd", sa.Numeric(10, 6)),
        sa.Column("total_tokens", sa.Integer()),
        sa.Column("avg_latency_ms", sa.Integer()),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column("created_by", UUID, sa.ForeignKey("users.id")),
        _created_at(),
    )

    op.create_table(
        "eval_results",
        _id(),
        sa.Column(
            "run_id",
            UUID,
            sa.ForeignKey("eval_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("row_index", sa.Integer(), nullable=False),
        sa.Column("input", sa.Text(), nullable=False),
        sa.Column("context", sa.Text()),
        sa.Column("expected_output", sa.Text()),
        sa.Column("actual_output", sa.Text(), nullable=False),
        sa.Column("scores", JSONB, nullable=False),
        sa.Column("pass_fail", JSONB, nullable=False),
        sa.Column("latency_ms", sa.Integer()),
        sa.Column("prompt_tokens", sa.Integer()),
        sa.Column("completion_tokens", sa.Integer()),
        sa.Column("cost_usd", sa.Numeric(10, 6)),
        sa.Column("flagged", sa.Boolean(), server_default="false"),
        sa.Column("review_status", sa.Text(), server_default="auto"),
        sa.Column("reviewer_id", UUID, sa.ForeignKey("users.id")),
        sa.Column("reviewer_notes", sa.Text()),
        _created_at(),
    )

    op.create_table(
        "redteam_attacks",
        _id(),
        sa.Column("org_id", UUID, sa.ForeignKey("organizations.id")),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("category", sa.Text(), nullable=False),
        sa.Column("severity", sa.Text(), server_default="medium"),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("is_builtin", sa.Boolean(), server_default="false"),
        sa.Column("tags", postgresql.ARRAY(sa.Text())),
        _created_at(),
    )

    op.create_table(
        "redteam_runs",
        _id(),
        sa.Column("org_id", UUID, sa.ForeignKey("organizations.id")),
        sa.Column("name", sa.Text()),
        sa.Column(
            "provider_config_id", UUID, sa.ForeignKey("provider_configs.id")
        ),
        sa.Column("attack_ids", postgresql.ARRAY(UUID)),
        sa.Column("status", sa.Text(), server_default="pending"),
        sa.Column("system_prompt", sa.Text()),
        sa.Column("results_summary", JSONB, server_default="{}"),
        sa.Column("risk_score", sa.Numeric(5, 2)),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column("created_by", UUID, sa.ForeignKey("users.id")),
        _created_at(),
    )

    op.create_table(
        "redteam_results",
        _id(),
        sa.Column(
            "run_id",
            UUID,
            sa.ForeignKey("redteam_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("attack_id", UUID, sa.ForeignKey("redteam_attacks.id")),
        sa.Column("payload_sent", sa.Text(), nullable=False),
        sa.Column("response", sa.Text(), nullable=False),
        sa.Column("is_vulnerable", sa.Boolean()),
        sa.Column("vulnerability_score", sa.Numeric(5, 2)),
        sa.Column("judge_reasoning", sa.Text()),
        sa.Column("latency_ms", sa.Integer()),
        _created_at(),
    )

    op.create_table(
        "baselines",
        _id(),
        sa.Column("org_id", UUID, sa.ForeignKey("organizations.id")),
        sa.Column("run_id", UUID, sa.ForeignKey("eval_runs.id")),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("pinned_scores", JSONB, nullable=False),
        sa.Column("created_by", UUID, sa.ForeignKey("users.id")),
        _created_at(),
    )

    op.create_table(
        "ci_gates",
        _id(),
        sa.Column("org_id", UUID, sa.ForeignKey("organizations.id")),
        sa.Column("suite_id", UUID, sa.ForeignKey("eval_suites.id")),
        sa.Column("dataset_id", UUID, sa.ForeignKey("datasets.id")),
        sa.Column(
            "provider_config_id", UUID, sa.ForeignKey("provider_configs.id")
        ),
        sa.Column("thresholds", JSONB, nullable=False),
        sa.Column("fail_on_regression", sa.Boolean(), server_default="true"),
        sa.Column("baseline_id", UUID, sa.ForeignKey("baselines.id")),
        sa.Column("is_active", sa.Boolean(), server_default="true"),
        _created_at(),
    )

    # Indexes (blueprint Section E).
    op.create_index("idx_eval_results_run_id", "eval_results", ["run_id"])
    op.create_index(
        "idx_eval_results_flagged", "eval_results", ["run_id", "flagged"]
    )
    op.create_index("idx_eval_runs_org_status", "eval_runs", ["org_id", "status"])
    op.create_index(
        "idx_dataset_rows_dataset", "dataset_rows", ["dataset_id", "row_index"]
    )
    op.create_index("idx_redteam_results_run", "redteam_results", ["run_id"])


def downgrade() -> None:
    op.drop_index("idx_redteam_results_run", table_name="redteam_results")
    op.drop_index("idx_dataset_rows_dataset", table_name="dataset_rows")
    op.drop_index("idx_eval_runs_org_status", table_name="eval_runs")
    op.drop_index("idx_eval_results_flagged", table_name="eval_results")
    op.drop_index("idx_eval_results_run_id", table_name="eval_results")

    for table in (
        "ci_gates",
        "baselines",
        "redteam_results",
        "redteam_runs",
        "redteam_attacks",
        "eval_results",
        "eval_runs",
        "eval_suites",
        "dataset_rows",
        "datasets",
        "provider_configs",
        "users",
        "organizations",
    ):
        op.drop_table(table)
