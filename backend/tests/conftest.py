"""Shared pytest fixtures.

The suite runs without a Postgres server: provider/CRUD tests use an in-memory
async SQLite database (the ORM types are dialect-portable). A valid test
``ENCRYPTION_KEY`` is injected so the AES-256-GCM service works, and litellm is
never called for real — tests patch the completion wrapper.
"""

# The test ENCRYPTION_KEY must be set in the environment *before* app modules are
# imported, so imports are intentionally interleaved with setup below.
# ruff: noqa: E402, I001

from __future__ import annotations

import base64
import os
from collections.abc import AsyncGenerator

# A deterministic, valid base64-encoded 32-byte key for the test session.
TEST_ENCRYPTION_KEY = base64.urlsafe_b64encode(
    b"evalforge-test-key-32-bytes!!_OK"
).decode()
os.environ["ENCRYPTION_KEY"] = TEST_ENCRYPTION_KEY

import pytest_asyncio  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.config import settings  # noqa: E402

# Ensure the settings singleton reflects the test key (settings is cached).
settings.ENCRYPTION_KEY = TEST_ENCRYPTION_KEY
# Rate limiting off by default so the suite isn't throttled; the rate-limit test
# re-enables it locally with a low limit.
settings.RATE_LIMIT_ENABLED = False

import pytest  # noqa: E402

from app.database import get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import (  # noqa: E402
    Baseline,
    CIGate,
    Dataset,
    DatasetRow,
    EvalResult,
    EvalRun,
    EvalSuite,
    Organization,
    ProviderConfig,
    RedteamAttack,
    RedteamResult,
    RedteamRun,
    ReportArtifact,
    SyntheticGeneration,
    User,
)

# Tables created in the SQLite test DB (all use portable column types).
_TEST_TABLES = [
    Organization.__table__,
    User.__table__,
    ProviderConfig.__table__,
    Dataset.__table__,
    DatasetRow.__table__,
    EvalSuite.__table__,
    EvalRun.__table__,
    EvalResult.__table__,
    RedteamAttack.__table__,
    RedteamRun.__table__,
    RedteamResult.__table__,
    Baseline.__table__,
    CIGate.__table__,
    SyntheticGeneration.__table__,
    ReportArtifact.__table__,
]


@pytest.fixture(autouse=True)
def _temp_storage(tmp_path, monkeypatch) -> None:
    """Point the storage service at a per-test temporary directory."""
    monkeypatch.setattr(settings, "STORAGE_DIR", str(tmp_path / "storage"))


@pytest_asyncio.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """Create a fresh in-memory SQLite DB with the portable tables tests need."""
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with engine.begin() as conn:
        for table in _TEST_TABLES:
            await conn.run_sync(lambda c, t=table: t.create(c, checkfirst=True))

    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    async with session_factory() as session:
        yield session

    await engine.dispose()


@pytest_asyncio.fixture
async def client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    """Async HTTP client bound to the ASGI app, using the test DB session."""

    async def _override_get_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()
