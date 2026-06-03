"""Guards against schema drift.

The rest of the suite builds tables directly from the ORM metadata
(``create_all``) and never runs the Alembic migrations, so a model change
without a matching migration would otherwise pass unnoticed. These tests render
the full migration chain to Postgres DDL (offline, no database connection) and
assert that the resulting tables/columns match ``Base.metadata`` exactly. A
second test guards the manually-maintained ``_TEST_TABLES`` list in conftest.
"""

from __future__ import annotations

import contextlib
import io
import re
from pathlib import Path

import pytest

from alembic import command
from alembic.config import Config
from app.config import settings
from app.models import Base

_BACKEND_DIR = Path(__file__).resolve().parents[1]


def _render_migration_sql(monkeypatch: pytest.MonkeyPatch) -> str:
    """Render the migration chain to Postgres DDL without touching a DB.

    ``alembic/env.py`` derives the offline URL from ``settings.DATABASE_URL``;
    we force a Postgres URL so the ``postgresql.UUID/JSONB/ARRAY`` column types
    compile. No connection is opened in offline (``--sql``) mode.
    """
    monkeypatch.setattr(settings, "DATABASE_URL", "postgresql+asyncpg://u:p@localhost/db")
    cfg = Config(str(_BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(_BACKEND_DIR / "alembic"))
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        command.upgrade(cfg, "head", sql=True)
    return buf.getvalue()


def _columns_from_sql(sql: str) -> dict[str, set[str]]:
    """Parse rendered DDL into ``{table: {column, ...}}``."""
    tables: dict[str, set[str]] = {}
    for match in re.finditer(r"CREATE TABLE (\w+) \((.*?)\n\);", sql, re.S):
        name, body = match.group(1), match.group(2)
        cols: set[str] = set()
        for raw in body.splitlines():
            line = raw.strip().rstrip(",")
            if not line:
                continue
            if re.match(r"(PRIMARY|FOREIGN|UNIQUE|CONSTRAINT|CHECK)\b", line, re.I):
                continue
            col = re.match(r"(\w+)\s", line)
            if col:
                cols.add(col.group(1))
        tables[name] = cols
    for match in re.finditer(r"ALTER TABLE (\w+) ADD COLUMN (\w+)", sql):
        tables.setdefault(match.group(1), set()).add(match.group(2))
    tables.pop("alembic_version", None)
    return tables


def test_migrations_match_models(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every ORM table/column is created by a migration and vice versa."""
    migration_tables = _columns_from_sql(_render_migration_sql(monkeypatch))
    orm_tables = {
        t.name: {c.name for c in t.columns} for t in Base.metadata.sorted_tables
    }

    assert set(orm_tables) == set(migration_tables), (
        "Table set differs between models and migrations: "
        f"model-only={set(orm_tables) - set(migration_tables)}, "
        f"migration-only={set(migration_tables) - set(orm_tables)}"
    )

    drift: dict[str, dict[str, list[str]]] = {}
    for table, orm_cols in orm_tables.items():
        mig_cols = migration_tables[table]
        missing = sorted(orm_cols - mig_cols)  # in model, absent from migration
        extra = sorted(mig_cols - orm_cols)  # in migration, absent from model
        if missing or extra:
            drift[table] = {
                "missing_from_migration": missing,
                "extra_in_migration": extra,
            }

    assert not drift, f"Schema drift between models and migrations: {drift}"


def test_test_tables_cover_all_models() -> None:
    """conftest._TEST_TABLES must include every ORM table (it's hand-maintained)."""
    from tests.conftest import _TEST_TABLES

    declared = {t.name for t in _TEST_TABLES}
    all_models = {t.name for t in Base.metadata.sorted_tables}
    assert all_models == declared, (
        "conftest._TEST_TABLES is out of sync with the ORM models: "
        f"missing={all_models - declared}, stale={declared - all_models}"
    )
