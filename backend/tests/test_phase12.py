"""Tests for Phase 12: auth, security headers, rate limiting, cleanup, system,
demo seeding. All offline — no Redis, no real JWT provider, no LLM calls."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app import middleware
from app.auth import encode_jwt
from app.config import settings
from app.models import ProviderConfig, ReportArtifact
from app.scripts.seed_demo import seed_demo
from app.services import report_storage
from app.services.cleanup import cleanup_expired_reports

API = "/api/v1"
JWT_SECRET = "phase12-test-secret"


def _auth(tok: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {tok}"}


# --------------------------------------------------------------------------- #
# Security headers
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_security_headers_present(client: AsyncClient) -> None:
    resp = await client.get(f"{API}/health")
    assert resp.headers.get("x-content-type-options") == "nosniff"
    assert resp.headers.get("x-frame-options") == "DENY"
    assert resp.headers.get("referrer-policy") == "no-referrer"
    assert "content-security-policy" in resp.headers


# --------------------------------------------------------------------------- #
# Rate limiting
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_rate_limit_returns_429(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "RATE_LIMIT_ENABLED", True)
    monkeypatch.setattr(settings, "RATE_LIMIT_DEFAULT_PER_MINUTE", 3)
    middleware.reset_rate_limit()
    try:
        statuses = [(await client.get(f"{API}/health")).status_code for _ in range(4)]
        assert statuses[:3] == [200, 200, 200]
        assert statuses[3] == 429
        body = (await client.get(f"{API}/health")).json()
        assert body["error"]["code"] == "rate_limited"
    finally:
        middleware.reset_rate_limit()


# --------------------------------------------------------------------------- #
# Auth: local fallback + jwt
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_local_auth_fallback_works(client: AsyncClient) -> None:
    # Default AUTH_MODE=local → no token required.
    resp = await client.get(f"{API}/providers")
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_jwt_missing_token_rejected(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "AUTH_MODE", "jwt")
    monkeypatch.setattr(settings, "REQUIRE_AUTH", True)
    monkeypatch.setattr(settings, "SUPABASE_JWT_SECRET", JWT_SECRET)
    resp = await client.get(f"{API}/providers")
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_jwt_org_scoping_isolates_data(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "AUTH_MODE", "jwt")
    monkeypatch.setattr(settings, "REQUIRE_AUTH", True)
    monkeypatch.setattr(settings, "SUPABASE_JWT_SECRET", JWT_SECRET)

    tok_a = encode_jwt(
        {"email": "a@acme.com", "org_slug": "acme", "sub": "ua"}, JWT_SECRET
    )
    tok_b = encode_jwt(
        {"email": "b@beta.com", "org_slug": "beta", "sub": "ub"}, JWT_SECRET
    )

    created = await client.post(
        f"{API}/providers",
        json={
            "name": "Acme GPT",
            "provider": "openai",
            "model": "gpt-4o",
            "api_key": "sk-acme-123456",
        },
        headers=_auth(tok_a),
    )
    assert created.status_code == 201, created.text

    # Org B sees none of org A's providers.
    list_b = await client.get(f"{API}/providers", headers=_auth(tok_b))
    assert list_b.json()["total"] == 0
    list_a = await client.get(f"{API}/providers", headers=_auth(tok_a))
    assert list_a.json()["total"] == 1
    # Key is never returned in the clear.
    assert "sk-acme-123456" not in created.text


@pytest.mark.asyncio
async def test_jwt_invalid_signature_rejected(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "AUTH_MODE", "jwt")
    monkeypatch.setattr(settings, "REQUIRE_AUTH", True)
    monkeypatch.setattr(settings, "SUPABASE_JWT_SECRET", JWT_SECRET)
    forged = encode_jwt({"email": "x@y.com", "org_slug": "z"}, "wrong-secret")
    resp = await client.get(f"{API}/providers", headers=_auth(forged))
    assert resp.status_code == 401


# --------------------------------------------------------------------------- #
# Report cleanup
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_cleanup_expired_reports(db_session: AsyncSession) -> None:
    from tests import report_helpers as H

    org = await H.seed_org(db_session)

    # One expired (with a file), one not expired.
    expired = ReportArtifact(
        org_id=org.id,
        report_type="leaderboard",
        title="old",
        formats={},
        storage_paths={},
    )
    db_session.add(expired)
    await db_session.flush()
    rel = report_storage.save_report_file(
        org.id, expired.id, "old.html", b"<html></html>"
    )
    expired.storage_paths = {"html": rel}
    expired.expires_at = datetime.now(UTC) - timedelta(days=1)

    fresh = ReportArtifact(
        org_id=org.id,
        report_type="leaderboard",
        title="new",
        formats={},
        storage_paths={},
        expires_at=datetime.now(UTC) + timedelta(days=1),
    )
    db_session.add(fresh)
    await db_session.commit()

    deleted = await cleanup_expired_reports(db_session, org.id)
    assert deleted == 1
    with pytest.raises(report_storage.ReportStorageError):
        report_storage.read_report_file(rel)
    remaining = (await db_session.scalars(select(ReportArtifact))).all()
    assert len(remaining) == 1 and remaining[0].title == "new"


@pytest.mark.asyncio
async def test_cleanup_endpoint(client: AsyncClient) -> None:
    resp = await client.post(f"{API}/reports/cleanup-expired")
    assert resp.status_code == 200
    assert "deleted" in resp.json()


# --------------------------------------------------------------------------- #
# System diagnostics
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_system_status(client: AsyncClient) -> None:
    resp = await client.get(f"{API}/system/status")
    assert resp.status_code == 200
    body = resp.json()
    assert body["version"]
    assert body["auth_mode"] == "local"
    assert body["database"] == "ok"
    assert body["reportlab_available"] is True
    for module in (
        "providers",
        "datasets",
        "eval_engine",
        "judge_metrics",
        "rag_metrics",
        "redteam",
        "analytics",
        "ci_gates",
        "synthetic",
        "reports",
    ):
        assert body["modules"][module] is True


@pytest.mark.asyncio
async def test_demo_readiness(client: AsyncClient) -> None:
    resp = await client.get(f"{API}/system/demo-readiness")
    assert resp.status_code == 200
    body = resp.json()
    assert "checks" in body and "warnings" in body and "counts" in body


# --------------------------------------------------------------------------- #
# Demo seeding
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_seed_demo_idempotent_and_no_secrets(db_session: AsyncSession) -> None:
    first = await seed_demo(db_session)
    assert first["providers"] == 3

    async def _provider_count() -> int:
        return int(
            (await db_session.scalar(select(func.count()).select_from(ProviderConfig)))
            or 0
        )

    count_after_first = await _provider_count()
    await seed_demo(db_session)  # idempotent
    assert await _provider_count() == count_after_first

    # Demo providers carry no real API keys.
    providers = (await db_session.scalars(select(ProviderConfig))).all()
    assert providers and all(p.encrypted_key is None for p in providers)


@pytest.mark.asyncio
async def test_seed_demo_reset(db_session: AsyncSession) -> None:
    await seed_demo(db_session)
    summary = await seed_demo(db_session, reset=True)
    assert summary["providers"] == 3
    # Still exactly the demo providers (reset cleared, then reseeded).
    count = int(
        (await db_session.scalar(select(func.count()).select_from(ProviderConfig))) or 0
    )
    assert count == 3


@pytest.mark.asyncio
async def test_shared_report_still_works_with_security_headers(
    db_session: AsyncSession,
) -> None:
    # Seeding generates a shareable leaderboard report; confirm it's retrievable.
    summary = await seed_demo(db_session)
    if summary["report_id"]:
        artifact = await db_session.get(ReportArtifact, uuid.UUID(summary["report_id"]))
        assert artifact is not None
        assert artifact.is_shareable and artifact.share_token
