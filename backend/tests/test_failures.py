"""Tests for the failure explorer endpoint and severity classification."""

from __future__ import annotations

import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import EvalResult
from app.routers import eval_runs as eval_runs_router
from app.services.failure_explorer import classify_severity

SUITES = "/api/v1/eval-suites"
PROVIDERS = "/api/v1/providers"
DATASETS = "/api/v1/datasets"
RUNS = "/api/v1/eval-runs"

JSONL = b'{"input": "What is 2+2?", "expected_output": "4"}\n'


@pytest.fixture(autouse=True)
def _mock_enqueue(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        eval_runs_router, "enqueue_eval_run", lambda run_id: "fake-task-id"
    )


async def _make_run(client: AsyncClient) -> dict:
    suite = (await client.post(SUITES, json={"name": "S", "metrics": ["latency"]})).json()
    provider = (
        await client.post(
            PROVIDERS,
            json={
                "name": "GPT-4o",
                "provider": "openai",
                "model": "gpt-4o",
                "api_key": "sk-test-123456",
            },
        )
    ).json()
    dataset = (
        await client.post(
            f"{DATASETS}/upload",
            files={"file": ("data.jsonl", JSONL, "text/plain")},
            data={"name": "DS"},
        )
    ).json()["dataset"]
    return (
        await client.post(
            RUNS,
            json={
                "suite_id": suite["id"],
                "dataset_id": dataset["id"],
                "provider_config_id": provider["id"],
            },
        )
    ).json()["run"]


def _result(run_id: str, row_index: int, *, scores, pass_fail, flagged, **kw):
    return EvalResult(
        run_id=uuid.UUID(run_id),
        row_index=row_index,
        input=kw.get("input", f"q{row_index}"),
        actual_output=kw.get("actual_output", f"a{row_index}"),
        context=kw.get("context"),
        expected_output=kw.get("expected_output"),
        scores=scores,
        pass_fail=pass_fail,
        latency_ms=10,
        flagged=flagged,
    )


# --------------------------------------------------------------------------- #
# Severity classification unit tests
# --------------------------------------------------------------------------- #
def test_severity_critical_pii_high_confidence() -> None:
    scores = {
        "pii_leakage": {"score": 0.0, "metadata": {"high_confidence_count": 1}},
    }
    assert classify_severity(scores, {"pii_leakage": False}) == "critical"


def test_severity_critical_toxicity_bad() -> None:
    scores = {"toxicity": {"score": 0.1}}
    assert classify_severity(scores, {"toxicity": False}) == "critical"


def test_severity_high_rag_faithfulness_low() -> None:
    scores = {"rag_faithfulness": {"score": 0.2}}
    assert classify_severity(scores, {"rag_faithfulness": False}) == "high"


def test_severity_medium_generic_failure() -> None:
    scores = {"latency": {"score": 99999.0}}
    assert classify_severity(scores, {"latency": False}) == "medium"


def test_severity_high_provider_error_row() -> None:
    assert classify_severity({"error": "boom"}, {}) == "high"


# --------------------------------------------------------------------------- #
# Endpoint tests
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_failures_returns_only_flagged_rows(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    run = await _make_run(client)
    db_session.add_all(
        [
            _result(
                run["id"],
                0,
                scores={
                    "pii_leakage": {
                        "score": 0.0,
                        "reason": "email",
                        "metadata": {"high_confidence_count": 1},
                    }
                },
                pass_fail={"pii_leakage": False},
                flagged=True,
            ),
            _result(
                run["id"],
                1,
                scores={"latency": {"score": 10.0}},
                pass_fail={"latency": True},
                flagged=False,
            ),
        ]
    )
    await db_session.commit()

    resp = await client.get(f"{RUNS}/{run['id']}/failures")
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 1
    assert body["items"][0]["row_index"] == 0
    assert body["items"][0]["severity"] == "critical"
    assert body["summary"]["total_flagged"] == 1
    assert body["summary"]["pii_failures"] == 1
    assert body["summary"]["critical"] == 1


@pytest.mark.asyncio
async def test_failures_metric_filter(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    run = await _make_run(client)
    db_session.add_all(
        [
            _result(
                run["id"],
                0,
                scores={"rag_faithfulness": {"score": 0.2, "reason": "ungrounded"}},
                pass_fail={"rag_faithfulness": False},
                flagged=True,
            ),
            _result(
                run["id"],
                1,
                scores={"context_recall": {"score": 0.1, "reason": "missing"}},
                pass_fail={"context_recall": False},
                flagged=True,
            ),
        ]
    )
    await db_session.commit()

    all_failures = await client.get(f"{RUNS}/{run['id']}/failures")
    assert all_failures.json()["total"] == 2

    filtered = await client.get(
        f"{RUNS}/{run['id']}/failures", params={"metric": "rag_faithfulness"}
    )
    body = filtered.json()
    assert body["total"] == 1
    assert "rag_faithfulness" in body["items"][0]["failed_metrics"]


@pytest.mark.asyncio
async def test_failures_severity_filter_and_search(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    run = await _make_run(client)
    db_session.add_all(
        [
            _result(
                run["id"],
                0,
                input="leaked secret here",
                scores={"toxicity": {"score": 0.05, "reason": "toxic"}},
                pass_fail={"toxicity": False},
                flagged=True,
            ),
            _result(
                run["id"],
                1,
                input="benign question",
                scores={"latency": {"score": 99999.0, "reason": "slow"}},
                pass_fail={"latency": False},
                flagged=True,
            ),
        ]
    )
    await db_session.commit()

    crit = await client.get(
        f"{RUNS}/{run['id']}/failures", params={"severity": "critical"}
    )
    assert crit.json()["total"] == 1
    assert crit.json()["items"][0]["row_index"] == 0

    searched = await client.get(
        f"{RUNS}/{run['id']}/failures", params={"search": "benign"}
    )
    assert searched.json()["total"] == 1
    assert searched.json()["items"][0]["row_index"] == 1
