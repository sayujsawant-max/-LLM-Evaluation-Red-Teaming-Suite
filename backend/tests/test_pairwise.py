"""Tests for pairwise (A vs B) evaluation: judge primitive, aggregation, service."""

from __future__ import annotations

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import EvalResult, EvalRun, Organization, ProviderConfig
from app.services.judge import llm_judge as judge_mod
from app.services.judge.llm_judge import LLMJudge
from app.services.pairwise import PairwiseService, aggregate_pairwise


# --------------------------------------------------------------------------- #
# Aggregation
# --------------------------------------------------------------------------- #
def test_aggregate_pairwise_counts_and_significance() -> None:
    winners = ["b"] * 9 + ["a"] * 1  # B wins 9/10 decisive
    agg = aggregate_pairwise(winners)
    assert agg["n"] == 10
    assert agg["wins_b"] == 9
    assert agg["wins_a"] == 1
    assert agg["ties"] == 0
    assert agg["significant"] is True  # 90% >> 50%


def test_aggregate_pairwise_ties_excluded_from_significance() -> None:
    agg = aggregate_pairwise(["tie", "tie", "a", "b"])
    assert agg["ties"] == 2
    assert agg["significant"] is False  # only 2 decisive, a coin flip


# --------------------------------------------------------------------------- #
# Judge primitive: position-bias mitigation
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_judge_pairwise_consistent_winner(monkeypatch: pytest.MonkeyPatch) -> None:
    # Judge always says the SECOND-listed response is best → on swap it flips,
    # so the same underlying response wins both orderings (no position bias).
    async def fake(**kwargs):
        return {"choices": [{"message": {"content": '{"winner": "b", "reason": "x"}'}}]}

    monkeypatch.setattr(judge_mod, "_acompletion", fake)
    result = await LLMJudge().judge_pairwise(input_text="q", output_a="A", output_b="B")
    # Round 1 (A,B) → "b"; round 2 (B,A) → "b" meaning original A. Disagreement.
    assert result["winner"] == "tie"
    assert result["position_bias"] is True


@pytest.mark.asyncio
async def test_judge_pairwise_true_winner_no_bias(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Judge always picks response "B" regardless of position → favors whatever is
    # in slot B → position bias, resolves to tie. To get a real winner, pick by
    # content: always prefer the response whose text == "GOOD".
    async def fake(**kwargs):
        content = kwargs["messages"][1]["content"]
        # Response A appears before Response B in the prompt.
        a_idx = content.index("Response A:")
        b_idx = content.index("Response B:")
        a_text = content[a_idx:b_idx]
        winner = "a" if "GOOD" in a_text else "b"
        return {
            "choices": [
                {"message": {"content": f'{{"winner": "{winner}", "reason": "r"}}'}}
            ]
        }

    monkeypatch.setattr(judge_mod, "_acompletion", fake)
    result = await LLMJudge().judge_pairwise(
        input_text="q", output_a="GOOD", output_b="bad"
    )
    assert result["winner"] == "a"
    assert result["position_bias"] is False


@pytest.mark.asyncio
async def test_judge_pairwise_error_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    async def boom(**kwargs):
        raise RuntimeError("judge down")

    monkeypatch.setattr(judge_mod, "_acompletion", boom)
    result = await LLMJudge().judge_pairwise(input_text="q", output_a="A", output_b="B")
    assert result["winner"] == "tie"
    assert result["error"]


# --------------------------------------------------------------------------- #
# Service: compare two runs over shared rows
# --------------------------------------------------------------------------- #
class _FakePairwiseJudge:
    """Judge stub: prefers run B on every row, never biased."""

    async def judge_pairwise(self, **kwargs):
        return {
            "winner": "b",
            "position_bias": False,
            "reason": "B better",
            "error": None,
        }


@pytest.mark.asyncio
async def test_pairwise_service_compares_shared_rows(db_session: AsyncSession) -> None:
    org = Organization(name="Local", slug="local-dev")
    db_session.add(org)
    await db_session.flush()
    prov = ProviderConfig(org_id=org.id, name="p", provider="openai", model="gpt-4o")
    db_session.add(prov)
    await db_session.flush()

    run_a = EvalRun(org_id=org.id, provider_config_id=prov.id, status="completed")
    run_b = EvalRun(org_id=org.id, provider_config_id=prov.id, status="completed")
    db_session.add_all([run_a, run_b])
    await db_session.flush()

    for idx in range(3):
        db_session.add_all(
            [
                EvalResult(
                    run_id=run_a.id,
                    row_index=idx,
                    input=f"q{idx}",
                    actual_output=f"a{idx}",
                    scores={},
                    pass_fail={},
                ),
                EvalResult(
                    run_id=run_b.id,
                    row_index=idx,
                    input=f"q{idx}",
                    actual_output=f"b{idx}",
                    scores={},
                    pass_fail={},
                ),
            ]
        )
    await db_session.commit()

    service = PairwiseService(db_session, judge=_FakePairwiseJudge())
    result = await service.compare_runs(run_a, run_b)

    assert result["compared_rows"] == 3
    assert result["summary"]["wins_b"] == 3
    assert result["summary"]["win_rate_b"] == 1.0
    assert len(result["items"]) == 3
