"""Tests for the synthetic generator service (parser, dedup, run flow, save).

All LLM calls are mocked — the suite runs fully offline, no Redis required.
"""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Dataset,
    DatasetRow,
    Organization,
    ProviderConfig,
    SyntheticGeneration,
)
from app.schemas.synthetic import (
    SyntheticGenerationCreate,
    SyntheticGenerationSaveRequest,
)
from app.services.encryption import encrypt_secret
from app.services.llm_client import LLMCompletionResult
from app.services.synthetic_generator import (
    SyntheticDatasetGenerator,
    deduplicate_rows,
    extract_jsonl_rows,
    parse_generated_jsonl,
)

GOOD_JSONL = (
    '{"id":"q1","input":"What is the capital of France?","context":"",'
    '"expected_output":"Paris","metadata":{"difficulty":"easy","tags":["geo"]}}\n'
    '{"id":"q2","input":"What is 2 plus 2?","context":"",'
    '"expected_output":"4","metadata":{"difficulty":"easy","tags":["math"]}}\n'
    '{"id":"q3","input":"Who wrote Hamlet?","context":"",'
    '"expected_output":"William Shakespeare",'
    '"metadata":{"difficulty":"medium","tags":["lit"]}}'
)

# Rows with non-empty input but empty expected_output → all invalid for general_qa.
ZERO_VALID_JSONL = (
    '{"id":"q1","input":"Question one?","expected_output":"","metadata":{}}\n'
    '{"id":"q2","input":"Question two?","expected_output":"","metadata":{}}'
)


class FakeLLM:
    """Stand-in LLM client returning canned text (or an error)."""

    def __init__(self, text: str = GOOD_JSONL, fail: bool = False) -> None:
        self.text = text
        self.fail = fail
        self.calls: list[dict] = []

    async def complete(self, **kwargs) -> LLMCompletionResult:
        self.calls.append(kwargs)
        if self.fail:
            return LLMCompletionResult(
                text="",
                latency_ms=5,
                raw_provider="openai",
                raw_model="gpt-4o",
                error="provider boom (sanitized by the client)",
            )
        return LLMCompletionResult(
            text=self.text, latency_ms=10, raw_provider="openai", raw_model="gpt-4o"
        )


async def _seed(db: AsyncSession) -> tuple[Organization, ProviderConfig]:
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
    db.add(provider)
    await db.flush()
    return org, provider


async def _make_generation(
    db: AsyncSession,
    org: Organization,
    provider: ProviderConfig,
    *,
    dataset_type: str = "general_qa",
    domain: str = "geography",
) -> SyntheticGeneration:
    config = SyntheticGenerationCreate(
        provider_config_id=provider.id,
        domain=domain,
        dataset_type=dataset_type,
        row_count=10,
    )
    gen = SyntheticGeneration(
        org_id=org.id,
        provider_config_id=provider.id,
        domain=domain,
        dataset_type=dataset_type,
        status="pending",
        requested_count=10,
        generation_config=config.model_dump(mode="json"),
        generated_rows=[],
        issues=[],
    )
    db.add(gen)
    await db.commit()
    await db.refresh(gen)
    return gen


# --------------------------------------------------------------------------- #
# Parser
# --------------------------------------------------------------------------- #
def test_parse_strict_jsonl() -> None:
    rows = parse_generated_jsonl(GOOD_JSONL)
    assert len(rows) == 3
    assert rows[0]["input"].startswith("What is the capital")


def test_parse_jsonl_inside_code_fence() -> None:
    fenced = f"```jsonl\n{GOOD_JSONL}\n```"
    rows = parse_generated_jsonl(fenced)
    assert len(rows) == 3


def test_parse_skips_blank_lines() -> None:
    text = '\n\n{"id":"a","input":"hi","expected_output":"yo","metadata":{}}\n\n'
    rows = parse_generated_jsonl(text)
    assert len(rows) == 1


def test_parse_collects_bad_line_errors() -> None:
    text = (
        '{"id":"a","input":"hi","expected_output":"yo","metadata":{}}\n'
        '{"id":"b", bad json here}\n'
        '{"id":"c","input":"ok","expected_output":"sure","metadata":{}}'
    )
    rows, errors = extract_jsonl_rows(text)
    assert len(rows) == 2
    assert len(errors) == 1
    assert "invalid JSON" in errors[0]


def test_parse_handles_extra_text_around_jsonl() -> None:
    text = (
        "Sure! Here is your dataset:\n"
        f"{GOOD_JSONL}\n"
        "Let me know if you need more rows."
    )
    rows = parse_generated_jsonl(text)
    assert len(rows) == 3


def test_parse_empty_output() -> None:
    rows, errors = extract_jsonl_rows("   ")
    assert rows == []
    assert errors


# --------------------------------------------------------------------------- #
# Deduplication
# --------------------------------------------------------------------------- #
def test_dedup_removes_duplicate_input() -> None:
    rows = [
        {"input": "What is AI?", "expected_output": "x"},
        {"input": "what is ai?", "expected_output": "y"},  # near-dup (case/space)
        {"input": "Different question", "expected_output": "z"},
    ]
    deduped, count = deduplicate_rows(rows)
    assert count == 1
    assert len(deduped) == 2


def test_dedup_counts_multiple_duplicates() -> None:
    rows = [{"input": "same"} for _ in range(4)]
    deduped, count = deduplicate_rows(rows)
    assert len(deduped) == 1
    assert count == 3


# --------------------------------------------------------------------------- #
# Generation service
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_start_generation_creates_pending(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    import app.workers.eval_tasks as tasks

    monkeypatch.setattr(tasks, "enqueue_synthetic_generation", lambda gid: "task-1")
    org, provider = await _seed(db_session)

    payload = SyntheticGenerationCreate(
        provider_config_id=provider.id, domain="geo", dataset_type="general_qa"
    )
    resp = await SyntheticDatasetGenerator(db_session).start_generation(payload, org.id)
    assert resp.status == "pending"
    assert resp.requested_count == 50


@pytest.mark.asyncio
async def test_run_generation_completes_with_mocked_llm(
    db_session: AsyncSession,
) -> None:
    org, provider = await _seed(db_session)
    gen = await _make_generation(db_session, org, provider)

    generator = SyntheticDatasetGenerator(db_session, llm_client=FakeLLM())
    await generator.run_generation(gen.id)

    await db_session.refresh(gen)
    assert gen.status == "completed"
    assert gen.valid_count == 3
    assert gen.generated_count == 3
    assert gen.progress_percent == 100
    # Rows are validated + carry a status.
    assert all(r["validation_status"] in ("valid", "warning") for r in gen.generated_rows)


@pytest.mark.asyncio
async def test_generation_passes_timeout_budget_to_provider(
    db_session: AsyncSession,
) -> None:
    """The configured generation timeout is forwarded to the LLM call."""
    from app.config import settings

    org, provider = await _seed(db_session)
    gen = await _make_generation(db_session, org, provider)

    llm = FakeLLM()
    await SyntheticDatasetGenerator(db_session, llm_client=llm).run_generation(gen.id)

    assert llm.calls, "LLM completion was never invoked"
    assert llm.calls[0]["timeout"] == settings.SYNTHETIC_GENERATION_TIMEOUT_SECONDS


@pytest.mark.asyncio
async def test_run_generation_failed_provider(db_session: AsyncSession) -> None:
    org, provider = await _seed(db_session)
    gen = await _make_generation(db_session, org, provider)

    generator = SyntheticDatasetGenerator(db_session, llm_client=FakeLLM(fail=True))
    await generator.run_generation(gen.id)

    await db_session.refresh(gen)
    assert gen.status == "failed"
    assert gen.error
    # Provider key must never leak into the stored error.
    assert "sk-secret" not in (gen.error or "")


@pytest.mark.asyncio
async def test_run_generation_zero_valid_marks_failed(
    db_session: AsyncSession,
) -> None:
    org, provider = await _seed(db_session)
    gen = await _make_generation(db_session, org, provider)

    generator = SyntheticDatasetGenerator(
        db_session, llm_client=FakeLLM(text=ZERO_VALID_JSONL)
    )
    await generator.run_generation(gen.id)

    await db_session.refresh(gen)
    assert gen.status == "failed"
    assert gen.valid_count == 0


@pytest.mark.asyncio
async def test_editing_rows_revalidates(db_session: AsyncSession) -> None:
    org, provider = await _seed(db_session)
    gen = await _make_generation(db_session, org, provider)
    await SyntheticDatasetGenerator(db_session, llm_client=FakeLLM()).run_generation(
        gen.id
    )
    await db_session.refresh(gen)

    # Replace with one valid + one invalid (empty input) row.
    new_rows = [
        {
            "temp_id": "keep",
            "input": "Valid question?",
            "context": None,
            "expected_output": "Yes",
            "metadata": {"difficulty": "easy"},
        },
        {
            "temp_id": "bad",
            "input": "",
            "context": None,
            "expected_output": "",
            "metadata": {},
        },
    ]
    gen = await SyntheticDatasetGenerator(db_session).revalidate_rows(gen, new_rows)
    assert gen.generated_count == 2
    assert gen.valid_count == 1
    statuses = {r["temp_id"]: r["validation_status"] for r in gen.generated_rows}
    assert statuses["keep"] == "valid"
    assert statuses["bad"] == "error"


@pytest.mark.asyncio
async def test_save_generation_creates_synthetic_dataset(
    db_session: AsyncSession,
) -> None:
    org, provider = await _seed(db_session)
    gen = await _make_generation(db_session, org, provider)
    await SyntheticDatasetGenerator(db_session, llm_client=FakeLLM()).run_generation(
        gen.id
    )

    dataset = await SyntheticDatasetGenerator(db_session).save_generation_as_dataset(
        gen.id, SyntheticGenerationSaveRequest(dataset_name="Geo golden set")
    )
    assert dataset.is_synthetic is True
    assert dataset.row_count == 3

    # Dataset + rows are persisted; generation is marked saved + linked.
    saved_rows = (
        await db_session.scalars(
            select(DatasetRow).where(DatasetRow.dataset_id == dataset.id)
        )
    ).all()
    assert len(saved_rows) == 3

    await db_session.refresh(gen)
    assert gen.status == "saved"
    assert gen.dataset_id == dataset.id


@pytest.mark.asyncio
async def test_cannot_save_failed_generation(db_session: AsyncSession) -> None:
    org, provider = await _seed(db_session)
    gen = await _make_generation(db_session, org, provider)
    await SyntheticDatasetGenerator(
        db_session, llm_client=FakeLLM(fail=True)
    ).run_generation(gen.id)

    with pytest.raises(ValueError):
        await SyntheticDatasetGenerator(db_session).save_generation_as_dataset(
            gen.id, SyntheticGenerationSaveRequest(dataset_name="nope")
        )


@pytest.mark.asyncio
async def test_run_generation_idempotent_when_terminal(
    db_session: AsyncSession,
) -> None:
    org, provider = await _seed(db_session)
    gen = await _make_generation(db_session, org, provider)
    gen.status = "cancelled"
    await db_session.commit()

    llm = FakeLLM()
    await SyntheticDatasetGenerator(db_session, llm_client=llm).run_generation(gen.id)
    # Terminal status → no LLM call.
    assert llm.calls == []


@pytest.mark.asyncio
async def test_run_generation_missing_provider(db_session: AsyncSession) -> None:
    org, provider = await _seed(db_session)
    gen = await _make_generation(db_session, org, provider)
    gen.provider_config_id = uuid.uuid4()  # dangling reference
    await db_session.commit()

    await SyntheticDatasetGenerator(db_session, llm_client=FakeLLM()).run_generation(
        gen.id
    )
    await db_session.refresh(gen)
    assert gen.status == "failed"


@pytest.mark.asyncio
async def test_saved_dataset_appears_synthetic_in_listing(
    db_session: AsyncSession,
) -> None:
    org, provider = await _seed(db_session)
    gen = await _make_generation(db_session, org, provider)
    await SyntheticDatasetGenerator(db_session, llm_client=FakeLLM()).run_generation(
        gen.id
    )
    await SyntheticDatasetGenerator(db_session).save_generation_as_dataset(
        gen.id, SyntheticGenerationSaveRequest(dataset_name="set")
    )
    synthetic = (
        await db_session.scalars(select(Dataset).where(Dataset.is_synthetic.is_(True)))
    ).all()
    assert len(synthetic) == 1
