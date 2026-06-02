"""add report_artifacts table

Phase 11 adds Reports & Exports. A report artifact stores metadata, a small
summary snapshot, and the relative storage paths of rendered files (HTML/JSON/
CSV/PDF) — never the full report bodies. Shareable reports carry a random,
unguessable share_token.

Revision ID: 0005_report_artifacts
Revises: 0004_synthetic_generations
Create Date: 2026-06-02

"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005_report_artifacts"
down_revision: str | None = "0004_synthetic_generations"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UUID = postgresql.UUID(as_uuid=True)
JSONB = postgresql.JSONB(astext_type=sa.Text())


def upgrade() -> None:
    op.create_table(
        "report_artifacts",
        sa.Column(
            "id", UUID, primary_key=True, server_default=sa.text("gen_random_uuid()")
        ),
        sa.Column("org_id", UUID, sa.ForeignKey("organizations.id")),
        sa.Column("report_type", sa.Text(), nullable=False),
        sa.Column("source_id", UUID),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("formats", JSONB, server_default="{}"),
        sa.Column("summary", JSONB, server_default="{}"),
        sa.Column("storage_paths", JSONB, server_default="{}"),
        sa.Column(
            "is_shareable", sa.Boolean(), nullable=False, server_default="false"
        ),
        sa.Column("share_token", sa.Text(), unique=True),
        sa.Column("created_by", UUID, sa.ForeignKey("users.id")),
        sa.Column("expires_at", sa.DateTime(timezone=True)),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_report_artifacts_org_id", "report_artifacts", ["org_id"]
    )
    op.create_index(
        "ix_report_artifacts_share_token", "report_artifacts", ["share_token"]
    )


def downgrade() -> None:
    op.drop_index("ix_report_artifacts_share_token", table_name="report_artifacts")
    op.drop_index("ix_report_artifacts_org_id", table_name="report_artifacts")
    op.drop_table("report_artifacts")
