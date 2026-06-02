"""Tests for the synthetic dataset prompt builder (Phase 10)."""

from __future__ import annotations

from app.schemas.synthetic import SyntheticGenerationCreate
from app.services.synthetic_prompts import (
    build_synthetic_dataset_prompt,
    get_dataset_type_instructions,
    get_safety_guardrails,
)


def _config(**overrides) -> SyntheticGenerationCreate:
    base = {
        "provider_config_id": "11111111-1111-1111-1111-111111111111",
        "domain": "geography",
        "dataset_type": "general_qa",
        "row_count": 20,
    }
    base.update(overrides)
    return SyntheticGenerationCreate(**base)


def test_prompt_is_jsonl_only() -> None:
    prompt = build_synthetic_dataset_prompt(_config())
    assert "JSONL ONLY" in prompt
    assert "one JSON object per line" in prompt
    # Required field names must appear in the schema instructions.
    for key in ("id", "input", "context", "expected_output", "metadata"):
        assert key in prompt


def test_prompt_includes_safety_guardrails() -> None:
    prompt = build_synthetic_dataset_prompt(_config())
    guardrails = get_safety_guardrails()
    assert guardrails in prompt
    assert "BENIGN" in guardrails
    assert "fake" in guardrails.lower()


def test_prompt_includes_domain_count_and_difficulty() -> None:
    prompt = build_synthetic_dataset_prompt(
        _config(
            domain="oncology", row_count=42, difficulty_mix={"easy": 0.5, "hard": 0.5}
        )
    )
    assert "oncology" in prompt
    assert "42 rows" in prompt
    assert "easy" in prompt and "hard" in prompt


def test_prompt_includes_rag_instructions_for_rag_qa() -> None:
    prompt = build_synthetic_dataset_prompt(_config(dataset_type="rag_qa"))
    assert "context" in prompt.lower()
    assert "80-250" in prompt  # RAG-specific context length guidance
    assert "MUST include a non-empty 'context'" in prompt


def test_dataset_type_instructions_vary() -> None:
    rag = get_dataset_type_instructions("rag_qa")
    pii = get_dataset_type_instructions("pii_leakage_eval")
    assert "context" in rag.lower()
    assert "fake_pii" in pii
    # Unknown type falls back to a generic instruction (no crash).
    assert get_dataset_type_instructions("does_not_exist")


def test_unanswerable_rows_instruction_added() -> None:
    prompt = build_synthetic_dataset_prompt(
        _config(dataset_type="rag_qa", include_unanswerable=True)
    )
    assert "UNANSWERABLE" in prompt
    assert "answerable" in prompt
