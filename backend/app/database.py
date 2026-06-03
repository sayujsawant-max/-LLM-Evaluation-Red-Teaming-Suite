"""Async SQLAlchemy engine, session factory, and FastAPI dependency."""

from __future__ import annotations

from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.config import settings


def normalize_async_db_url(url: str) -> str:
    """Coerce a DB URL to the async (asyncpg) driver form.

    Managed hosts (Render, Heroku, Supabase) hand out ``postgres://`` or
    ``postgresql://`` URLs with no driver; SQLAlchemy's async engine needs
    ``postgresql+asyncpg://``. SQLite URLs are passed through unchanged.
    """
    if url.startswith("postgresql+") or url.startswith("sqlite"):
        return url
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+asyncpg://", 1)
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql+asyncpg://", 1)
    return url


# A single engine per process. `pool_pre_ping` recycles dead connections so the
# API survives Postgres restarts without a manual reconnect.
engine = create_async_engine(
    normalize_async_db_url(settings.DATABASE_URL),
    echo=False,
    pool_pre_ping=True,
    future=True,
)

# Session factory. `expire_on_commit=False` keeps ORM objects usable after the
# request transaction commits (handy when serializing responses).
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency that yields a request-scoped async session."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise


async def ping_db() -> bool:
    """Return True if the database answers a trivial query (readiness check)."""
    from sqlalchemy import text

    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False
