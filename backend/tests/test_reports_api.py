"""Tests for the reports API (offline — no LLM/Redis/network)."""

from __future__ import annotations

import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from tests import report_helpers as H

REPORTS = "/api/v1/reports"


async def _seed_eval(db: AsyncSession):
    org = await H.seed_org(db)
    provider = await H.seed_provider(db, org)
    run = await H.seed_eval_run(db, org, provider)
    await db.commit()
    return run


@pytest.mark.asyncio
async def test_preview_endpoint(client: AsyncClient, db_session: AsyncSession) -> None:
    run = await _seed_eval(db_session)
    resp = await client.post(
        f"{REPORTS}/preview",
        json={"report_type": "eval_run", "source_id": str(run.id)},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["report_type"] == "eval_run"
    assert "html" in body["available_formats"]


@pytest.mark.asyncio
async def test_generate_and_list(client: AsyncClient, db_session: AsyncSession) -> None:
    run = await _seed_eval(db_session)
    resp = await client.post(
        REPORTS,
        json={
            "report_type": "eval_run",
            "source_id": str(run.id),
            "formats": ["html", "json", "csv"],
        },
    )
    assert resp.status_code == 201, resp.text
    artifact = resp.json()["artifact"]
    assert set(artifact["formats"]) == {"html", "json", "csv"}

    listing = await client.get(REPORTS)
    assert listing.json()["total"] == 1
    filtered = await client.get(REPORTS, params={"report_type": "redteam_run"})
    assert filtered.json()["total"] == 0


@pytest.mark.asyncio
async def test_download_formats(client: AsyncClient, db_session: AsyncSession) -> None:
    run = await _seed_eval(db_session)
    report_id = (
        await client.post(
            REPORTS,
            json={
                "report_type": "eval_run",
                "source_id": str(run.id),
                "formats": ["html", "json", "csv"],
            },
        )
    ).json()["artifact"]["id"]

    html = await client.get(f"{REPORTS}/{report_id}/download", params={"format": "html"})
    assert html.status_code == 200
    assert "text/html" in html.headers["content-type"]
    assert html.text.startswith("<!doctype html>")

    js = await client.get(f"{REPORTS}/{report_id}/download", params={"format": "json"})
    assert "application/json" in js.headers["content-type"]

    csv_resp = await client.get(
        f"{REPORTS}/{report_id}/download", params={"format": "csv"}
    )
    assert "text/csv" in csv_resp.headers["content-type"]


@pytest.mark.asyncio
async def test_invalid_format_returns_400(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    run = await _seed_eval(db_session)
    report_id = (
        await client.post(
            REPORTS,
            json={
                "report_type": "eval_run",
                "source_id": str(run.id),
                "formats": ["json"],
            },
        )
    ).json()["artifact"]["id"]
    # 'pdf' was not generated for this report.
    resp = await client.get(f"{REPORTS}/{report_id}/download", params={"format": "pdf"})
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_missing_source_returns_400(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await H.seed_org(db_session)
    await db_session.commit()
    resp = await client.post(REPORTS, json={"report_type": "eval_run"})
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_unknown_source_returns_404(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await H.seed_org(db_session)
    await db_session.commit()
    resp = await client.post(
        REPORTS,
        json={"report_type": "eval_run", "source_id": str(uuid.uuid4())},
    )
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_share_and_shared_endpoints(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    run = await _seed_eval(db_session)
    report_id = (
        await client.post(
            REPORTS,
            json={
                "report_type": "eval_run",
                "source_id": str(run.id),
                "formats": ["html", "json"],
            },
        )
    ).json()["artifact"]["id"]

    share = await client.post(f"{REPORTS}/{report_id}/share")
    assert share.status_code == 200
    token = share.json()["share_token"]
    assert len(token) > 20  # unguessable

    shared = await client.get(f"{REPORTS}/shared/{token}")
    assert shared.status_code == 200
    assert shared.json()["title"]

    dl = await client.get(f"{REPORTS}/shared/{token}/download", params={"format": "html"})
    assert dl.status_code == 200
    assert dl.text.startswith("<!doctype html>")

    # Bad token → 404, never leaks anything.
    assert (await client.get(f"{REPORTS}/shared/not-a-real-token")).status_code == 404


@pytest.mark.asyncio
async def test_leaderboard_report_no_source(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await _seed_eval(db_session)
    resp = await client.post(
        REPORTS, json={"report_type": "leaderboard", "formats": ["json"]}
    )
    assert resp.status_code == 201, resp.text


@pytest.mark.asyncio
async def test_delete_report(client: AsyncClient, db_session: AsyncSession) -> None:
    run = await _seed_eval(db_session)
    report_id = (
        await client.post(
            REPORTS,
            json={"report_type": "eval_run", "source_id": str(run.id)},
        )
    ).json()["artifact"]["id"]
    resp = await client.delete(f"{REPORTS}/{report_id}")
    assert resp.status_code == 204
    assert (await client.get(f"{REPORTS}/{report_id}")).status_code == 404
