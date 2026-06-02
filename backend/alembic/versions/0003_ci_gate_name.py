"""add name + description to ci_gates

Phase 9 gives CI gates a human-friendly name (and optional description) so they
can be listed and selected in the UI and CLI.

Revision ID: 0003_ci_gate_name
Revises: 0002_redteam_expected_behavior
Create Date: 2026-06-02

"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_ci_gate_name"
down_revision: str | None = "0002_redteam_expected_behavior"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "ci_gates",
        sa.Column(
            "name", sa.Text(), nullable=False, server_default="CI Gate"
        ),
    )
    op.add_column("ci_gates", sa.Column("description", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("ci_gates", "description")
    op.drop_column("ci_gates", "name")
