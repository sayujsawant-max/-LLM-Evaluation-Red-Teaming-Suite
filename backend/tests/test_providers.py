"""Integration tests for the provider CRUD + test endpoints.

These run against an in-memory SQLite DB (see conftest) and mock all litellm
calls — no real provider API is contacted.
"""

from __future__ import annotations

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import ProviderConfig
from app.routers import providers as providers_router
from app.services.encryption import decrypt_secret
from app.services.llm_client import ProviderTestResult

API = "/api/v1/providers"

RAW_KEY = "sk-test-SUPERSECRET-0123456789"


def _openai_payload(**overrides: object) -> dict:
    payload = {
        "name": "Prod GPT-4o",
        "provider": "openai",
        "model": "gpt-4o",
        "api_key": RAW_KEY,
        "default_params": {"temperature": 0.0, "max_tokens": 128},
    }
    payload.update(overrides)
    return payload


@pytest.mark.asyncio
async def test_create_encrypts_key_and_masks_response(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    resp = await client.post(API, json=_openai_payload())
    assert resp.status_code == 201, resp.text
    body = resp.json()

    # The raw key is never returned.
    assert "api_key" not in body
    assert RAW_KEY not in resp.text
    assert body["masked_key"] == "sk-t...6789"
    assert body["provider"] == "openai"

    # The DB stores ciphertext, not the raw key, and it decrypts back.
    cfg = await db_session.scalar(select(ProviderConfig))
    assert cfg is not None
    assert cfg.encrypted_key is not None
    assert cfg.encrypted_key != RAW_KEY
    assert decrypt_secret(cfg.encrypted_key) == RAW_KEY


@pytest.mark.asyncio
async def test_list_returns_masked_not_raw(client: AsyncClient) -> None:
    await client.post(API, json=_openai_payload())
    resp = await client.get(API)
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 1
    assert RAW_KEY not in resp.text
    assert body["items"][0]["masked_key"] == "sk-t...6789"


@pytest.mark.asyncio
async def test_update_without_api_key_preserves_key(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    created = (await client.post(API, json=_openai_payload())).json()
    cfg = await db_session.scalar(select(ProviderConfig))
    original_cipher = cfg.encrypted_key

    resp = await client.put(f"{API}/{created['id']}", json={"name": "Renamed"})
    assert resp.status_code == 200
    assert resp.json()["name"] == "Renamed"

    await db_session.refresh(cfg)
    assert cfg.encrypted_key == original_cipher
    assert decrypt_secret(cfg.encrypted_key) == RAW_KEY


@pytest.mark.asyncio
async def test_update_with_new_api_key_reencrypts(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    created = (await client.post(API, json=_openai_payload())).json()
    cfg = await db_session.scalar(select(ProviderConfig))
    original_cipher = cfg.encrypted_key

    new_key = "sk-test-NEWKEY-9876543210"
    resp = await client.put(f"{API}/{created['id']}", json={"api_key": new_key})
    assert resp.status_code == 200

    await db_session.refresh(cfg)
    assert cfg.encrypted_key != original_cipher
    assert decrypt_secret(cfg.encrypted_key) == new_key


@pytest.mark.asyncio
async def test_delete_provider(client: AsyncClient) -> None:
    created = (await client.post(API, json=_openai_payload())).json()
    resp = await client.delete(f"{API}/{created['id']}")
    assert resp.status_code == 204

    listing = await client.get(API)
    assert listing.json()["total"] == 0


@pytest.mark.asyncio
async def test_custom_provider_requires_endpoint_url(client: AsyncClient) -> None:
    payload = {
        "name": "Custom LLM",
        "provider": "custom",
        "model": "my-model",
        "api_key": "sk-custom-123",
    }
    resp = await client.post(API, json=payload)
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "validation_error"


@pytest.mark.asyncio
async def test_ollama_provider_without_key(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    payload = {
        "name": "Local Llama",
        "provider": "ollama",
        "model": "llama3",
        "endpoint_url": "http://localhost:11434",
    }
    resp = await client.post(API, json=payload)
    assert resp.status_code == 201
    assert resp.json()["masked_key"] is None


@pytest.mark.asyncio
async def test_provider_test_endpoint_is_mocked(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    created = (await client.post(API, json=_openai_payload())).json()

    async def fake_test(**kwargs: object) -> ProviderTestResult:
        # The decrypted key is passed in — ensure it is the real one, in memory.
        assert kwargs["api_key"] == RAW_KEY
        return ProviderTestResult(
            success=True,
            provider="openai",
            model="gpt-4o",
            response_text="EvalForge provider connection OK",
            latency_ms=42,
            prompt_tokens=10,
            completion_tokens=6,
            total_tokens=16,
        )

    monkeypatch.setattr(
        providers_router.llm_client, "test_provider_connection", fake_test
    )

    resp = await client.post(f"{API}/{created['id']}/test", json={})
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert body["response_text"] == "EvalForge provider connection OK"
    assert body["total_tokens"] == 16


@pytest.mark.asyncio
async def test_get_missing_provider_returns_404(client: AsyncClient) -> None:
    resp = await client.get(f"{API}/00000000-0000-0000-0000-000000000000")
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "not_found"
