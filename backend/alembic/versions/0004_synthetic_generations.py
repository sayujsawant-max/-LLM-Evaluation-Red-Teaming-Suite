"""add synthetic_generations table

Phase 10 adds synthetic dataset generation. A generation job stores its config,
generated rows, and validation issues in JSON until the user explicitly saves
the result as a real dataset (``is_synthetic=true``).

Revision ID: 0004_synthetic_generations
Revises: 0003_ci_gate_name
Create Date: 2026-06-02

"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004_synthetic_generations"
down_revision: str | None = "0003_ci_gate_name"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UUID = postgresql.UUID(as_uuid=True)
JSONB = postgresql.JSONB(astext_type=sa.Text())


def upgrade() -> None:
    op.create_table(
        "synthetic_generations",
        sa.Column(
            "id", UUID, primary_key=True, server_default=sa.text("gen_random_uuid()")
        ),
        sa.Column("org_id", UUID, sa.ForeignKey("organizations.id")),
        sa.Column("name", sa.Text()),
        sa.Column(
            "provider_config_id", UUID, sa.ForeignKey("provider_configs.id")
        ),
        sa.Column("domain", sa.Text(), nullable=False),
        sa.Column("dataset_type", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False, server_default="pending"),
        sa.Column("requested_count", sa.Integer(), server_default="0"),
        sa.Column("generated_count", sa.Integer(), server_default="0"),
        sa.Column("valid_count", sa.Integer(), server_default="0"),
        sa.Column("duplicate_count", sa.Integer(), server_default="0"),
        sa.Column("issue_count", sa.Integer(), server_default="0"),
        sa.Column("progress_percent", sa.Integer(), server_default="0"),
        sa.Column("generation_config", JSONB, server_default="{}"),
        sa.Column("generated_rows", JSONB, server_default="[]"),
        sa.Column("issues", JSONB, server_default="[]"),
        sa.Column("dataset_id", UUID, sa.ForeignKey("datasets.id")),
        sa.Column("celery_task_id", sa.Text()),
        sa.Column("error", sa.Text()),
        sa.Column("created_by", UUID, sa.ForeignKey("users.id")),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_synthetic_generations_org_id",
        "synthetic_generations",
        ["org_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_synthetic_generations_org_id", table_name="synthetic_generations"
    )
    op.drop_table("synthetic_generations")
