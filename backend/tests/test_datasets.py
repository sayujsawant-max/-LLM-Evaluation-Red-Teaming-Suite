"""Integration tests for the dataset management endpoints.

Uses the in-memory SQLite DB and a per-test temp storage dir (see conftest).
"""

from __future__ import annotations

import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Dataset, DatasetRow

API = "/api/v1/datasets"

JSONL = (
    b'{"id": "q1", "input": "What is 2+2?", "expected_output": "4", '
    b'"metadata": {"difficulty": "easy"}}\n'
    b'{"id": "q2", "input": "Capital of France?", "context": "France...", '
    b'"expected_output": "Paris", "metadata": {"difficulty": "hard"}}\n'
)

CSV = (
    b"id,input,context,expected_output,domain,difficulty,tags\n"
    b'q1,"What is 2+2?",,"4",math,easy,"a,b"\n'
    b'q2,"Capital of France?","France...","Paris",geo,hard,geography\n'
)


def _jsonl_file(content: bytes = JSONL, name: str = "data.jsonl") -> dict:
    return {"file": (name, content, "application/jsonl")}


async def _upload(client: AsyncClient, content: bytes, name: str, **form: str) -> dict:
    resp = await client.post(
        f"{API}/upload",
        files={"file": (name, content, "text/plain")},
        data={"name": form.get("ds_name", "Test DS"), **form},
    )
    return resp


@pytest.mark.asyncio
async def test_upload_jsonl_creates_dataset_and_rows(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    resp = await _upload(client, JSONL, "data.jsonl", domain="finance", tags="x,y")
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["dataset"]["format"] == "jsonl"
    assert body["dataset"]["row_count"] == 2
    assert body["dataset"]["tags"] == ["x", "y"]
    assert body["validation"]["valid"] is True

    rows = await db_session.scalar(select(func.count()).select_from(DatasetRow))
    assert rows == 2
    # The original file was written to storage.
    ds = await db_session.scalar(select(Dataset))
    assert ds.storage_path is not None
    from app.services import storage

    assert storage.read_dataset_file(ds.storage_path) == JSONL


@pytest.mark.asyncio
async def test_upload_csv_creates_dataset_and_rows(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    resp = await _upload(client, CSV, "data.csv")
    assert resp.status_code == 201, resp.text
    assert resp.json()["dataset"]["format"] == "csv"
    rows = await db_session.scalar(select(func.count()).select_from(DatasetRow))
    assert rows == 2


@pytest.mark.asyncio
async def test_validate_does_not_save(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    resp = await client.post(
        f"{API}/validate", files={"file": ("data.jsonl", JSONL, "text/plain")}
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["valid"] is True
    assert body["row_count"] == 2
    assert len(body["preview_rows"]) == 2

    count = await db_session.scalar(select(func.count()).select_from(Dataset))
    assert count == 0


@pytest.mark.asyncio
async def test_upload_invalid_returns_400_with_issues(client: AsyncClient) -> None:
    bad = b'{"context": "missing input"}\n'
    resp = await _upload(client, bad, "bad.jsonl")
    assert resp.status_code == 400
    body = resp.json()
    assert body["error"]["code"] == "dataset_validation_error"
    assert body["error"]["details"]["error_count"] >= 1


@pytest.mark.asyncio
async def test_unsupported_extension_fails(client: AsyncClient) -> None:
    resp = await _upload(client, b"hello", "data.txt")
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "unsupported_format"


@pytest.mark.asyncio
async def test_list_and_get_detail(client: AsyncClient) -> None:
    await _upload(client, JSONL, "data.jsonl", domain="finance")
    listing = await client.get(API)
    assert listing.status_code == 200
    assert listing.json()["total"] == 1

    # Filter by domain.
    filtered = await client.get(API, params={"domain": "finance"})
    assert filtered.json()["total"] == 1
    none = await client.get(API, params={"domain": "legal"})
    assert none.json()["total"] == 0

    ds_id = listing.json()["items"][0]["id"]
    detail = await client.get(f"{API}/{ds_id}")
    assert detail.status_code == 200
    assert detail.json()["id"] == ds_id


@pytest.mark.asyncio
async def test_paginated_rows_with_filters(client: AsyncClient) -> None:
    created = (await _upload(client, JSONL, "data.jsonl")).json()
    ds_id = created["dataset"]["id"]

    rows = await client.get(f"{API}/{ds_id}/rows", params={"limit": 1})
    body = rows.json()
    assert body["total"] == 2
    assert len(body["items"]) == 1
    assert body["limit"] == 1

    # Difficulty filter (stored in metadata).
    hard = await client.get(f"{API}/{ds_id}/rows", params={"difficulty": "hard"})
    assert hard.json()["total"] == 1
    assert hard.json()["items"][0]["metadata"]["difficulty"] == "hard"

    # Search by input text.
    found = await client.get(f"{API}/{ds_id}/rows", params={"search": "France"})
    assert found.json()["total"] == 1


@pytest.mark.asyncio
async def test_update_metadata(client: AsyncClient) -> None:
    created = (await _upload(client, JSONL, "data.jsonl")).json()
    ds_id = created["dataset"]["id"]
    resp = await client.put(f"{API}/{ds_id}", json={"name": "Renamed", "domain": "legal"})
    assert resp.status_code == 200
    assert resp.json()["name"] == "Renamed"
    assert resp.json()["domain"] == "legal"


@pytest.mark.asyncio
async def test_create_version(client: AsyncClient, db_session: AsyncSession) -> None:
    created = (await _upload(client, JSONL, "data.jsonl")).json()
    ds_id = created["dataset"]["id"]

    resp = await client.post(f"{API}/{ds_id}/version", json={})
    assert resp.status_code == 201
    fork = resp.json()
    assert fork["version"] == 2
    assert fork["parent_id"] == ds_id

    # Rows were copied.
    fork_rows = await db_session.scalar(
        select(func.count())
        .select_from(DatasetRow)
        .where(DatasetRow.dataset_id == uuid.UUID(fork["id"]))
    )
    assert fork_rows == 2


@pytest.mark.asyncio
async def test_delete_removes_rows_and_file(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    created = (await _upload(client, JSONL, "data.jsonl")).json()
    ds_id = created["dataset"]["id"]
    storage_path = created["dataset"]["storage_path"]

    from app.services import storage

    assert storage.read_dataset_file(storage_path) == JSONL

    resp = await client.delete(f"{API}/{ds_id}")
    assert resp.status_code == 204

    count = await db_session.scalar(select(func.count()).select_from(Dataset))
    assert count == 0
    rows = await db_session.scalar(select(func.count()).select_from(DatasetRow))
    assert rows == 0
    with pytest.raises(storage.StorageError):
        storage.read_dataset_file(storage_path)


@pytest.mark.asyncio
async def test_storage_rejects_path_traversal() -> None:
    from app.services import storage

    with pytest.raises(storage.StorageError):
        storage.read_dataset_file("../../etc/passwd")
