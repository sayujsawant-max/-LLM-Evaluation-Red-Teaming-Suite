"""Tests for the synthetic dataset generation API (Celery enqueue mocked)."""

from __future__ import annotations

import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import SyntheticGeneration
from app.workers import eval_tasks

PROVIDERS = "/api/v1/providers"
SYN = "/api/v1/synthetic"

VALID_ROWS = [
    {
        "temp_id": "r1",
        "input": "What is the capital of France?",
        "context": None,
        "expected_output": "Paris",
        "metadata": {"difficulty": "easy", "tags": ["geo"]},
        "validation_status": "valid",
        "issues": [],
    },
    {
        "temp_id": "r2",
        "input": "What is 2 + 2?",
        "context": None,
        "expected_output": "4",
        "metadata": {"difficulty": "easy", "tags": ["math"]},
        "validation_status": "valid",
        "issues": [],
    },
]


@pytest.fixture(autouse=True)
def _mock_enqueue(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        eval_tasks, "enqueue_synthetic_generation", lambda gid: "fake-task-id"
    )


async def _make_provider(client: AsyncClient) -> str:
    resp = await client.post(
        PROVIDERS,
        json={
            "name": "GPT-4o",
            "provider": "openai",
            "model": "gpt-4o",
            "api_key": "sk-test-123456",
        },
    )
    return resp.json()["id"]


async def _create_generation(client: AsyncClient, **overrides) -> dict:
    provider_id = overrides.pop("provider_id", None) or await _make_provider(client)
    body = {
        "provider_config_id": provider_id,
        "domain": "geography",
        "dataset_type": "general_qa",
        "row_count": 10,
    }
    body.update(overrides)
    resp = await client.post(f"{SYN}/generations", json=body)
    return resp.json()


async def _force_completed(
    db: AsyncSession, generation_id: str, rows: list[dict] | None = None
) -> None:
    """Simulate a finished worker run by writing rows directly."""
    gen = await db.scalar(
        select(SyntheticGeneration).where(
            SyntheticGeneration.id == uuid.UUID(generation_id)
        )
    )
    rows = rows if rows is not None else VALID_ROWS
    gen.generated_rows = rows
    gen.generated_count = len(rows)
    gen.valid_count = sum(1 for r in rows if r["validation_status"] != "error")
    gen.status = "completed"
    gen.progress_percent = 100
    await db.commit()


# --------------------------------------------------------------------------- #
# Create / list / status
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_create_generation(client: AsyncClient) -> None:
    body = await _create_generation(client)
    assert body["status"] == "pending"
    assert body["requested_count"] == 10
    assert body["dataset_type"] == "general_qa"


@pytest.mark.asyncio
async def test_create_generation_missing_provider(client: AsyncClient) -> None:
    resp = await client.post(
        f"{SYN}/generations",
        json={
            "provider_config_id": str(uuid.uuid4()),
            "domain": "geo",
            "dataset_type": "general_qa",
        },
    )
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_create_generation_unsupported_type(client: AsyncClient) -> None:
    provider_id = await _make_provider(client)
    resp = await client.post(
        f"{SYN}/generations",
        json={
            "provider_config_id": provider_id,
            "domain": "geo",
            "dataset_type": "not_a_real_type",
        },
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_list_generations(client: AsyncClient) -> None:
    await _create_generation(client)
    listing = await client.get(f"{SYN}/generations")
    assert listing.json()["total"] == 1

    # Filter by dataset_type.
    filtered = await client.get(
        f"{SYN}/generations", params={"dataset_type": "general_qa"}
    )
    assert filtered.json()["total"] == 1
    none = await client.get(f"{SYN}/generations", params={"dataset_type": "rag_qa"})
    assert none.json()["total"] == 0


@pytest.mark.asyncio
async def test_get_generation_status(client: AsyncClient) -> None:
    body = await _create_generation(client)
    resp = await client.get(f"{SYN}/generations/{body['id']}")
    assert resp.status_code == 200
    assert resp.json()["status"] == "pending"


# --------------------------------------------------------------------------- #
# Preview / edit / delete rows
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_preview_generation(client: AsyncClient, db_session: AsyncSession) -> None:
    body = await _create_generation(client)
    await _force_completed(db_session, body["id"])

    preview = await client.get(f"{SYN}/generations/{body['id']}/preview")
    assert preview.status_code == 200
    data = preview.json()
    assert data["valid_count"] == 2
    assert len(data["rows"]) == 2


@pytest.mark.asyncio
async def test_edit_rows_revalidates(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    body = await _create_generation(client)
    await _force_completed(db_session, body["id"])

    # Submit one valid + one invalid row.
    rows = [
        VALID_ROWS[0],
        {
            "temp_id": "bad",
            "input": "",
            "context": None,
            "expected_output": "",
            "metadata": {},
            "validation_status": "valid",
            "issues": [],
        },
    ]
    resp = await client.put(f"{SYN}/generations/{body['id']}/rows", json={"rows": rows})
    assert resp.status_code == 200
    data = resp.json()
    assert data["generated_count"] == 2
    assert data["valid_count"] == 1


@pytest.mark.asyncio
async def test_delete_row(client: AsyncClient, db_session: AsyncSession) -> None:
    body = await _create_generation(client)
    await _force_completed(db_session, body["id"])
    resp = await client.delete(f"{SYN}/generations/{body['id']}/rows/r1")
    assert resp.status_code == 200
    assert resp.json()["generated_count"] == 1


# --------------------------------------------------------------------------- #
# Save
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_save_generation_creates_dataset(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    body = await _create_generation(client)
    await _force_completed(db_session, body["id"])

    resp = await client.post(
        f"{SYN}/generations/{body['id']}/save",
        json={"dataset_name": "Geo golden", "tags": ["synthetic", "geo"]},
    )
    assert resp.status_code == 201, resp.text
    dataset = resp.json()["dataset"]
    assert dataset["is_synthetic"] is True
    assert dataset["row_count"] == 2

    # Dataset appears in /datasets with is_synthetic filter.
    listing = await client.get("/api/v1/datasets", params={"is_synthetic": "true"})
    assert listing.json()["total"] == 1


@pytest.mark.asyncio
async def test_cannot_save_failed_generation(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    body = await _create_generation(client)
    gen = await db_session.scalar(
        select(SyntheticGeneration).where(SyntheticGeneration.id == uuid.UUID(body["id"]))
    )
    gen.status = "failed"
    gen.error = "boom"
    await db_session.commit()

    resp = await client.post(
        f"{SYN}/generations/{body['id']}/save",
        json={"dataset_name": "nope"},
    )
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_cannot_save_zero_valid_rows(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    body = await _create_generation(client)
    bad_rows = [
        {
            "temp_id": "x",
            "input": "q",
            "context": None,
            "expected_output": "a",
            "metadata": {},
            "validation_status": "error",
            "issues": ["bad"],
        }
    ]
    await _force_completed(db_session, body["id"], rows=bad_rows)
    resp = await client.post(
        f"{SYN}/generations/{body['id']}/save",
        json={"dataset_name": "nope"},
    )
    assert resp.status_code == 400


# --------------------------------------------------------------------------- #
# Cancel / delete
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_cancel_generation(client: AsyncClient) -> None:
    body = await _create_generation(client)
    resp = await client.post(f"{SYN}/generations/{body['id']}/cancel")
    assert resp.status_code == 200
    assert resp.json()["generation"]["status"] == "cancelled"


@pytest.mark.asyncio
async def test_delete_unsaved_generation(client: AsyncClient) -> None:
    body = await _create_generation(client)
    resp = await client.delete(f"{SYN}/generations/{body['id']}")
    assert resp.status_code == 204
    # Gone now.
    missing = await client.get(f"{SYN}/generations/{body['id']}")
    assert missing.status_code == 404


@pytest.mark.asyncio
async def test_cannot_delete_saved_generation(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    body = await _create_generation(client)
    await _force_completed(db_session, body["id"])
    await client.post(
        f"{SYN}/generations/{body['id']}/save", json={"dataset_name": "keep"}
    )
    resp = await client.delete(f"{SYN}/generations/{body['id']}")
    assert resp.status_code == 400
