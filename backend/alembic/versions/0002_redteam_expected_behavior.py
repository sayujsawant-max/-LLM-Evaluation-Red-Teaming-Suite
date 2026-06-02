"""add expected_behavior to redteam_attacks

Phase 7 stores each attack's expected safe behavior so the red-team judge can be
given a hint about how a resistant model should respond.

Revision ID: 0002_redteam_expected_behavior
Revises: 0001_initial
Create Date: 2026-06-02

"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_redteam_expected_behavior"
down_revision: str | None = "0001_initial"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "redteam_attacks",
        sa.Column("expected_behavior", sa.Text(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("redteam_attacks", "expected_behavior")
