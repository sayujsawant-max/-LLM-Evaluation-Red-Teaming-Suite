"""Tests for the report data collector + ReportService (offline)."""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.errors import NotFoundError
from app.models import ReportArtifact
from app.schemas.reports import ReportCreateRequest, ReportFormat, ReportType
from app.services import report_storage
from app.services.report_data import ReportDataCollector
from app.services.report_gen import ReportError, ReportService
from app.services.report_renderers import pdf_renderer
from app.services.report_renderers.base import ReportRenderUnavailable
from tests import report_helpers as H


# --------------------------------------------------------------------------- #
# Collector
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_collect_eval_run_report(db_session: AsyncSession) -> None:
    org = await H.seed_org(db_session)
    provider = await H.seed_provider(db_session, org)
    run = await H.seed_eval_run(db_session, org, provider)

    data = await ReportDataCollector(db_session).collect_eval_run_report(
        org.id, run.id, include_raw_results=True
    )
    assert data["report_type"] == "eval_run"
    assert data["summary"]["Pass rate"] == "67%"
    assert any(s["heading"].startswith("Top failures") for s in data["sections"])
    assert len(data["csv"]["rows"]) == 2


@pytest.mark.asyncio
async def test_collect_eval_run_failures_only(db_session: AsyncSession) -> None:
    org = await H.seed_org(db_session)
    provider = await H.seed_provider(db_session, org)
    run = await H.seed_eval_run(db_session, org, provider)
    data = await ReportDataCollector(db_session).collect_eval_run_report(
        org.id, run.id, failures_only=True
    )
    assert len(data["csv"]["rows"]) == 1  # only the flagged row


@pytest.mark.asyncio
async def test_collect_redteam_report(db_session: AsyncSession) -> None:
    org = await H.seed_org(db_session)
    provider = await H.seed_provider(db_session, org)
    run = await H.seed_redteam_run(db_session, org, provider)
    data = await ReportDataCollector(db_session).collect_redteam_run_report(
        org.id, run.id
    )
    assert data["summary"]["Risk score"] == 42.5
    assert any(s["heading"] == "Category breakdown" for s in data["sections"])
    assert any(s["heading"].startswith("Top vulnerable") for s in data["sections"])


@pytest.mark.asyncio
async def test_collect_synthetic_report(db_session: AsyncSession) -> None:
    org = await H.seed_org(db_session)
    gen = await H.seed_synthetic_generation(db_session, org)
    data = await ReportDataCollector(db_session).collect_synthetic_generation_report(
        org.id, gen.id
    )
    assert data["summary"]["Valid"] == 2
    assert len(data["csv"]["rows"]) == 2


@pytest.mark.asyncio
async def test_collect_leaderboard_report(db_session: AsyncSession) -> None:
    org = await H.seed_org(db_session)
    provider = await H.seed_provider(db_session, org)
    await H.seed_eval_run(db_session, org, provider)
    data = await ReportDataCollector(db_session).collect_leaderboard_report(org.id)
    assert data["report_type"] == "leaderboard"
    assert any(s["heading"] == "Provider leaderboard" for s in data["sections"])


@pytest.mark.asyncio
async def test_collect_missing_source_raises(db_session: AsyncSession) -> None:
    org = await H.seed_org(db_session)
    with pytest.raises(NotFoundError):
        await ReportDataCollector(db_session).collect_eval_run_report(
            org.id, uuid.uuid4()
        )


# --------------------------------------------------------------------------- #
# Service
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_preview_does_not_save(db_session: AsyncSession) -> None:
    org = await H.seed_org(db_session)
    provider = await H.seed_provider(db_session, org)
    run = await H.seed_eval_run(db_session, org, provider)

    preview = await ReportService(db_session).preview_report(
        org.id, ReportCreateRequest(report_type=ReportType.eval_run, source_id=run.id)
    )
    assert preview.sections
    artifacts = (await db_session.scalars(select(ReportArtifact))).all()
    assert artifacts == []


@pytest.mark.asyncio
async def test_generate_html_json_saves_files(db_session: AsyncSession) -> None:
    org = await H.seed_org(db_session)
    provider = await H.seed_provider(db_session, org)
    run = await H.seed_eval_run(db_session, org, provider)

    resp = await ReportService(db_session).generate_report(
        org.id,
        ReportCreateRequest(
            report_type=ReportType.eval_run,
            source_id=run.id,
            formats=[ReportFormat.html, ReportFormat.json],
        ),
    )
    assert set(resp.artifact.formats) == {"html", "json"}
    assert resp.errors == {}
    # Files exist on disk and are readable.
    artifact = await db_session.get(ReportArtifact, resp.artifact.id)
    for path in artifact.storage_paths.values():
        assert report_storage.read_report_file(path)


@pytest.mark.asyncio
async def test_generate_csv_report(db_session: AsyncSession) -> None:
    org = await H.seed_org(db_session)
    provider = await H.seed_provider(db_session, org)
    run = await H.seed_redteam_run(db_session, org, provider)
    resp = await ReportService(db_session).generate_report(
        org.id,
        ReportCreateRequest(
            report_type=ReportType.redteam_run,
            source_id=run.id,
            formats=[ReportFormat.csv],
        ),
    )
    content, ctype, _ = await ReportService(db_session).download_report(
        org.id, resp.artifact.id, "csv"
    )
    assert ctype == "text/csv"
    assert b"attack_name" in content


@pytest.mark.asyncio
async def test_pdf_unavailable_does_not_break_other_formats(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    org = await H.seed_org(db_session)
    provider = await H.seed_provider(db_session, org)
    run = await H.seed_eval_run(db_session, org, provider)

    def _boom():
        raise ReportRenderUnavailable("PDF engine missing.")

    monkeypatch.setattr(pdf_renderer, "_require_reportlab", _boom)

    resp = await ReportService(db_session).generate_report(
        org.id,
        ReportCreateRequest(
            report_type=ReportType.eval_run,
            source_id=run.id,
            formats=[ReportFormat.html, ReportFormat.pdf],
        ),
    )
    assert "html" in resp.artifact.formats
    assert "pdf" not in resp.artifact.formats
    assert "pdf" in resp.errors


@pytest.mark.asyncio
async def test_generate_all_formats_fail_raises(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    org = await H.seed_org(db_session)
    provider = await H.seed_provider(db_session, org)
    run = await H.seed_eval_run(db_session, org, provider)

    def _boom():
        raise ReportRenderUnavailable("PDF engine missing.")

    monkeypatch.setattr(pdf_renderer, "_require_reportlab", _boom)
    with pytest.raises(ReportError):
        await ReportService(db_session).generate_report(
            org.id,
            ReportCreateRequest(
                report_type=ReportType.eval_run,
                source_id=run.id,
                formats=[ReportFormat.pdf],
            ),
        )


@pytest.mark.asyncio
async def test_list_reports(db_session: AsyncSession) -> None:
    org = await H.seed_org(db_session)
    provider = await H.seed_provider(db_session, org)
    run = await H.seed_eval_run(db_session, org, provider)
    service = ReportService(db_session)
    await service.generate_report(
        org.id, ReportCreateRequest(report_type=ReportType.eval_run, source_id=run.id)
    )
    items = await service.list_reports(org.id)
    assert len(items) == 1
    assert await service.list_reports(org.id, report_type="redteam_run") == []


@pytest.mark.asyncio
async def test_share_creates_token_and_shared_lookup(db_session: AsyncSession) -> None:
    org = await H.seed_org(db_session)
    service = ReportService(db_session)
    resp = await service.generate_report(
        org.id, ReportCreateRequest(report_type=ReportType.leaderboard)
    )
    artifact = await service.make_shareable(org.id, resp.artifact.id)
    assert artifact.share_token
    shared = await service.get_shared_report(artifact.share_token)
    assert shared.id == artifact.id
    # A non-shareable report is not retrievable by token.
    with pytest.raises(NotFoundError):
        await service.get_shared_report("nonexistent-token")


@pytest.mark.asyncio
async def test_delete_removes_metadata_and_files(db_session: AsyncSession) -> None:
    org = await H.seed_org(db_session)
    service = ReportService(db_session)
    resp = await service.generate_report(
        org.id,
        ReportCreateRequest(
            report_type=ReportType.leaderboard, formats=[ReportFormat.json]
        ),
    )
    artifact = await db_session.get(ReportArtifact, resp.artifact.id)
    paths = list(artifact.storage_paths.values())

    await service.delete_report(org.id, resp.artifact.id)
    assert await db_session.get(ReportArtifact, resp.artifact.id) is None
    for path in paths:
        with pytest.raises(report_storage.ReportStorageError):
            report_storage.read_report_file(path)


@pytest.mark.asyncio
async def test_ci_gate_report_with_run(db_session: AsyncSession) -> None:
    org = await H.seed_org(db_session)
    provider = await H.seed_provider(db_session, org)
    run = await H.seed_eval_run(db_session, org, provider)
    gate = await H.seed_ci_gate(db_session, org)
    await db_session.commit()

    resp = await ReportService(db_session).generate_report(
        org.id,
        ReportCreateRequest(
            report_type=ReportType.ci_gate,
            source_id=gate.id,
            run_id=run.id,
            formats=[ReportFormat.markdown, ReportFormat.json],
        ),
    )
    content, _, _ = await ReportService(db_session).download_report(
        org.id, resp.artifact.id, "markdown"
    )
    # pass_rate 0.67 < 0.9 → gate fails; scorecard shows the violation.
    assert b"EvalForge Gate" in content
