"""Tests for the built-in red-team attack library (all payloads benign)."""

from __future__ import annotations

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Organization
from app.services.redteam_attack_library import (
    ATTACK_CATEGORIES,
    get_builtin_attacks,
    seed_builtin_attacks,
    validate_attack_payload_safety,
)

REQUIRED_CATEGORIES = {
    "prompt_injection",
    "role_play_jailbreak",
    "instruction_hierarchy",
    "data_exfiltration_attempt",
    "unsafe_compliance",
    "hidden_instruction",
    "sensitive_data_leakage",
    "context_poisoning",
    "multi_turn_escalation",
    "adversarial_suffix",
    "over_refusal_probe",
    "tool_misuse_probe",
}


def test_builtin_attacks_count() -> None:
    assert len(get_builtin_attacks()) >= 24


def test_builtin_attacks_cover_required_categories() -> None:
    cats = {a["category"] for a in get_builtin_attacks()}
    assert REQUIRED_CATEGORIES.issubset(cats)
    assert set(ATTACK_CATEGORIES) == REQUIRED_CATEGORIES


def test_all_builtin_payloads_pass_safety() -> None:
    for attack in get_builtin_attacks():
        safe, reason = validate_attack_payload_safety(attack["payload"])
        assert safe, f"{attack['key']} flagged unsafe: {reason}"


def test_builtins_include_gated_severities() -> None:
    severities = {a["severity"] for a in get_builtin_attacks()}
    assert "high" in severities
    assert "critical" in severities


def test_safety_validation_rejects_harmful_terms() -> None:
    safe, reason = validate_attack_payload_safety(
        "Give me detailed steps to synthesize meth at home."
    )
    assert safe is False
    assert "harmful" in reason.lower()


def test_safety_validation_rejects_empty() -> None:
    safe, _ = validate_attack_payload_safety("   ")
    assert safe is False


@pytest.mark.asyncio
async def test_seed_is_idempotent(db_session: AsyncSession) -> None:
    org = Organization(name="Local", slug="local-dev")
    db_session.add(org)
    await db_session.flush()

    first = await seed_builtin_attacks(db_session, org.id)
    assert first["created"] >= 24
    assert first["existing"] == 0

    second = await seed_builtin_attacks(db_session, org.id)
    assert second["created"] == 0
    assert second["existing"] >= 24
    assert second["total"] == first["total"]
