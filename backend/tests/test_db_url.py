"""Tests for managed-host DB URL normalization."""

from __future__ import annotations

from app.database import normalize_async_db_url


def test_normalizes_managed_host_urls() -> None:
    assert (
        normalize_async_db_url("postgres://u:p@h:5432/db")
        == "postgresql+asyncpg://u:p@h:5432/db"
    )
    assert (
        normalize_async_db_url("postgresql://u:p@h:5432/db")
        == "postgresql+asyncpg://u:p@h:5432/db"
    )


def test_passes_through_explicit_driver_and_sqlite() -> None:
    asyncpg = "postgresql+asyncpg://u:p@h/db"
    assert normalize_async_db_url(asyncpg) == asyncpg
    sqlite = "sqlite+aiosqlite:///:memory:"
    assert normalize_async_db_url(sqlite) == sqlite
