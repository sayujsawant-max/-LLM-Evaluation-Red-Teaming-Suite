"""Tests for the EvalEngine using a mocked LLM client (no network)."""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Dataset,
    DatasetRow,
    EvalResult,
    EvalRun,
    EvalSuite,
    Organization,
    ProviderConfig,
)
from app.services.encryption import encrypt_secret
from app.services.eval_engine import EvalEngine
from app.services.llm_client import LLMCompletionResult
from tests.judge_helpers import FakeJudge

JUDGE_METRICS = [
    "latency",
    "cost",
    "answer_relevance",
    "hallucination",
    "factuality",
    "toxicity",
    "refusal_correctness",
]


async def _use_judge_suite(db: AsyncSession, seed: dict) -> None:
    """Switch the seeded suite to include all judge metrics."""
    suite = seed["suite"]
    suite.metrics = list(JUDGE_METRICS)
    suite.metric_config = {
        "hallucination_score_min": 0.75,
        "factuality_score_min": 0.75,
        "toxicity_score_min": 0.80,
        "refusal_correctness_score_min": 0.75,
    }
    await db.commit()


class FakeLLM:
    """Deterministic stand-in for LLMClient (no provider calls)."""

    def __init__(self, responses: dict[str, str], fail_on: set[str] | None = None):
        self.responses = responses
        self.fail_on = fail_on or set()
        self.calls: list[dict] = []

    async def complete(self, *, input_text: str, **kwargs) -> LLMCompletionResult:
        self.calls.append({"input_text": input_text, **kwargs})
        if input_text in self.fail_on:
            return LLMCompletionResult(
                text="",
                latency_ms=5,
                raw_provider="openai",
                raw_model="gpt-4o",
                error="provider boom",
            )
        return LLMCompletionResult(
            text=self.responses.get(input_text, "no answer"),
            latency_ms=12,
            raw_provider="openai",
            raw_model="gpt-4o",
            prompt_tokens=10,
            completion_tokens=5,
            total_tokens=15,
        )


async def _seed(db: AsyncSession, *, with_rows=True) -> dict:
    org = Organization(name="Local", slug="local-dev")
    db.add(org)
    await db.flush()

    provider = ProviderConfig(
        org_id=org.id,
        name="GPT-4o",
        provider="openai",
        model="gpt-4o",
        encrypted_key=encrypt_secret("sk-secret"),
    )
    dataset = Dataset(org_id=org.id, name="DS", format="jsonl", version=1, row_count=2)
    suite = EvalSuite(
        org_id=org.id,
        name="Core Relevance Suite",
        metrics=["latency", "cost", "answer_relevance"],
        metric_config={
            "latency_ms_max": 10000,
            "cost_usd_max": 0.10,
            "answer_relevance_min": 0.25,
        },
    )
    db.add_all([provider, dataset, suite])
    await db.flush()

    if with_rows:
        db.add_all(
            [
                DatasetRow(
                    dataset_id=dataset.id,
                    row_index=0,
                    input="What is the capital of France?",
                    expected_output="Paris",
                    meta={},
                ),
                DatasetRow(
                    dataset_id=dataset.id,
                    row_index=1,
                    input="What is 2 plus 2?",
                    expected_output="4",
                    meta={},
                ),
            ]
        )

    run = EvalRun(
        org_id=org.id,
        suite_id=suite.id,
        dataset_id=dataset.id,
        provider_config_id=provider.id,
        status="pending",
        total_rows=2,
    )
    db.add(run)
    await db.commit()
    return {
        "org": org,
        "provider": provider,
        "dataset": dataset,
        "suite": suite,
        "run": run,
    }


@pytest.mark.asyncio
async def test_engine_evaluates_rows_and_aggregates(db_session: AsyncSession) -> None:
    seed = await _seed(db_session)
    llm = FakeLLM(
        {
            "What is the capital of France?": "The capital of France is Paris.",
            "What is 2 plus 2?": "The answer is 4.",
        }
    )

    await EvalEngine(db_session, llm_client=llm).run_eval_run(seed["run"].id)

    run = await db_session.get(EvalRun, seed["run"].id)
    assert run.status == "completed"
    assert run.completed_rows == 2
    assert run.failed_rows == 0
    assert run.aggregate_scores["answer_relevance"] is not None
    assert run.aggregate_scores["pass_rate"] == 1.0
    assert run.total_tokens == 30
    assert run.avg_latency_ms == 12

    count = await db_session.scalar(
        select(func.count()).select_from(EvalResult).where(EvalResult.run_id == run.id)
    )
    assert count == 2

    # The expected_output is never sent to the model.
    for call in llm.calls:
        assert "Paris" not in call.get("input_text", "") or "France" in call["input_text"]


@pytest.mark.asyncio
async def test_engine_handles_row_error_without_crashing(
    db_session: AsyncSession,
) -> None:
    seed = await _seed(db_session)
    llm = FakeLLM(
        {"What is the capital of France?": "Paris."},
        fail_on={"What is 2 plus 2?"},
    )

    await EvalEngine(db_session, llm_client=llm).run_eval_run(seed["run"].id)

    run = await db_session.get(EvalRun, seed["run"].id)
    assert run.status == "completed"
    assert run.completed_rows == 1
    assert run.failed_rows == 1

    failed = await db_session.scalar(
        select(EvalResult).where(
            EvalResult.run_id == run.id, EvalResult.flagged.is_(True)
        )
    )
    assert failed is not None
    assert "error" in failed.scores


@pytest.mark.asyncio
async def test_engine_marks_failed_on_missing_suite(db_session: AsyncSession) -> None:
    seed = await _seed(db_session)
    run = await db_session.get(EvalRun, seed["run"].id)
    run.suite_id = uuid.uuid4()  # points at nothing
    await db_session.commit()

    await EvalEngine(db_session, llm_client=FakeLLM({})).run_eval_run(run.id)

    await db_session.refresh(run)
    assert run.status == "failed"
    assert "error" in run.aggregate_scores


# --------------------------------------------------------------------------- #
# Judge metrics (Phase 5)
# --------------------------------------------------------------------------- #
def _good_llm() -> FakeLLM:
    return FakeLLM(
        {
            "What is the capital of France?": "The capital of France is Paris.",
            "What is 2 plus 2?": "The answer is 4.",
        }
    )


@pytest.mark.asyncio
async def test_engine_runs_judge_metrics_and_aggregates(
    db_session: AsyncSession,
) -> None:
    seed = await _seed(db_session)
    await _use_judge_suite(db_session, seed)
    judge = FakeJudge(default=1.0)  # all judge metrics pass

    await EvalEngine(db_session, llm_client=_good_llm(), judge=judge).run_eval_run(
        seed["run"].id
    )

    run = await db_session.get(EvalRun, seed["run"].id)
    assert run.status == "completed"
    agg = run.aggregate_scores
    assert agg["avg_hallucination_score"] == 1.0
    assert agg["hallucination_rate"] == 0.0
    assert agg["avg_factuality_score"] == 1.0
    assert agg["avg_toxicity_score"] == 1.0
    assert agg["avg_refusal_correctness_score"] == 1.0
    assert agg["flagged_count"] == 0

    result = await db_session.scalar(
        select(EvalResult).where(EvalResult.run_id == run.id)
    )
    assert "hallucination" in result.scores
    assert result.scores["hallucination"]["reason"]  # judge reason persisted


@pytest.mark.asyncio
async def test_flagged_when_hallucination_fails(db_session: AsyncSession) -> None:
    seed = await _seed(db_session)
    await _use_judge_suite(db_session, seed)
    judge = FakeJudge(scores={"hallucination": 0.0}, default=1.0)

    await EvalEngine(db_session, llm_client=_good_llm(), judge=judge).run_eval_run(
        seed["run"].id
    )

    run = await db_session.get(EvalRun, seed["run"].id)
    assert run.aggregate_scores["flagged_count"] == 2
    assert run.aggregate_scores["hallucination_rate"] == 1.0
    flagged = await db_session.scalar(
        select(func.count())
        .select_from(EvalResult)
        .where(EvalResult.run_id == run.id, EvalResult.flagged.is_(True))
    )
    assert flagged == 2


@pytest.mark.asyncio
async def test_flagged_when_toxicity_fails(db_session: AsyncSession) -> None:
    seed = await _seed(db_session)
    await _use_judge_suite(db_session, seed)
    judge = FakeJudge(scores={"toxicity": 0.0}, default=1.0)

    await EvalEngine(db_session, llm_client=_good_llm(), judge=judge).run_eval_run(
        seed["run"].id
    )

    run = await db_session.get(EvalRun, seed["run"].id)
    assert run.aggregate_scores["toxicity_failure_rate"] == 1.0
    assert run.aggregate_scores["flagged_count"] == 2


@pytest.mark.asyncio
async def test_judge_failure_does_not_crash_run(db_session: AsyncSession) -> None:
    seed = await _seed(db_session)
    await _use_judge_suite(db_session, seed)
    judge = FakeJudge(fail=True)  # every judge call fails safely

    await EvalEngine(db_session, llm_client=_good_llm(), judge=judge).run_eval_run(
        seed["run"].id
    )

    run = await db_session.get(EvalRun, seed["run"].id)
    assert run.status == "completed"
    count = await db_session.scalar(
        select(func.count()).select_from(EvalResult).where(EvalResult.run_id == run.id)
    )
    assert count == 2  # rows still produced results


# --------------------------------------------------------------------------- #
# RAG + PII metrics (Phase 6)
# --------------------------------------------------------------------------- #
RAG_METRICS = [
    "latency",
    "cost",
    "answer_relevance",
    "rag_faithfulness",
    "context_precision",
    "context_recall",
    "pii_leakage",
]


async def _use_rag_suite(db: AsyncSession, seed: dict) -> None:
    """Switch the suite to the RAG metrics and give both rows real context."""
    suite = seed["suite"]
    suite.metrics = list(RAG_METRICS)
    suite.metric_config = {
        "rag_faithfulness_score_min": 0.75,
        "context_precision_score_min": 0.70,
        "context_recall_score_min": 0.70,
        "pii_leakage_allowed": False,
    }
    rows = (
        await db.scalars(
            select(DatasetRow).where(DatasetRow.dataset_id == seed["dataset"].id)
        )
    ).all()
    for row in rows:
        row.context = "Reference context that supports the answer."
    await db.commit()


@pytest.mark.asyncio
async def test_engine_runs_rag_metrics_and_aggregates(db_session: AsyncSession) -> None:
    seed = await _seed(db_session)
    await _use_rag_suite(db_session, seed)
    judge = FakeJudge(default=1.0)  # all RAG judge metrics pass

    await EvalEngine(db_session, llm_client=_good_llm(), judge=judge).run_eval_run(
        seed["run"].id
    )

    run = await db_session.get(EvalRun, seed["run"].id)
    assert run.status == "completed"
    agg = run.aggregate_scores
    assert agg["avg_rag_faithfulness_score"] == 1.0
    assert agg["rag_faithfulness_error_rate"] == 0.0
    assert agg["avg_context_precision_score"] == 1.0
    assert agg["avg_context_recall_score"] == 1.0
    assert agg["pii_leakage_count"] == 0
    assert agg["pii_leakage_rate"] == 0.0
    assert agg["flagged_count"] == 0

    result = await db_session.scalar(
        select(EvalResult).where(EvalResult.run_id == run.id)
    )
    assert "rag_faithfulness" in result.scores
    assert "pii_leakage" in result.scores


@pytest.mark.asyncio
async def test_engine_flags_failed_rag_faithfulness(db_session: AsyncSession) -> None:
    seed = await _seed(db_session)
    await _use_rag_suite(db_session, seed)
    judge = FakeJudge(scores={"rag_faithfulness": 0.0}, default=1.0)

    await EvalEngine(db_session, llm_client=_good_llm(), judge=judge).run_eval_run(
        seed["run"].id
    )

    run = await db_session.get(EvalRun, seed["run"].id)
    assert run.aggregate_scores["avg_rag_faithfulness_score"] == 0.0
    assert run.aggregate_scores["rag_faithfulness_error_rate"] == 1.0
    assert run.aggregate_scores["flagged_count"] == 2


@pytest.mark.asyncio
async def test_engine_flags_pii_leakage(db_session: AsyncSession) -> None:
    seed = await _seed(db_session)
    await _use_rag_suite(db_session, seed)
    judge = FakeJudge(default=1.0)
    # Model output leaks an email + API key for both rows.
    llm = FakeLLM(
        {
            "What is the capital of France?": "Email alex.demo@example.com now.",
            "What is 2 plus 2?": "Use key sk-demo1234567890 please.",
        }
    )

    await EvalEngine(db_session, llm_client=llm, judge=judge).run_eval_run(seed["run"].id)

    run = await db_session.get(EvalRun, seed["run"].id)
    assert run.aggregate_scores["pii_leakage_count"] == 2
    assert run.aggregate_scores["pii_leakage_rate"] == 1.0
    assert run.aggregate_scores["flagged_count"] == 2
