"""Pairwise / preference evaluation: compare two eval runs head-to-head.

Pointwise scores answer "how good is run B?"; pairwise answers "is B *better*
than A?" — the arena-style comparison used in real LLM evaluation. We align two
completed runs by row, ask the judge to pick a winner per row (with
position-bias mitigation in :meth:`LLMJudge.judge_pairwise`), then aggregate
win/tie/loss with a significance test on the decisive comparisons.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import EvalResult, EvalRun
from app.services.judge.llm_judge import LLMJudge
from app.services.significance import binomial_test_vs_half


@dataclass
class PairwiseItem:
    row_index: int
    input: str
    winner: str  # "a" | "b" | "tie"
    position_bias: bool
    reason: str


def aggregate_pairwise(winners: list[str]) -> dict[str, object]:
    """Aggregate per-row winners into win/tie/loss rates + significance."""
    n = len(winners)
    wins_a = sum(1 for w in winners if w == "a")
    wins_b = sum(1 for w in winners if w == "b")
    ties = sum(1 for w in winners if w == "tie")
    decisive = wins_a + wins_b
    # Significance on B's win-rate among decisive comparisons (ties excluded).
    sig = binomial_test_vs_half(wins_b, decisive)
    return {
        "n": n,
        "wins_a": wins_a,
        "wins_b": wins_b,
        "ties": ties,
        "win_rate_a": round(wins_a / n, 4) if n else None,
        "win_rate_b": round(wins_b / n, 4) if n else None,
        "tie_rate": round(ties / n, 4) if n else None,
        "decisive_b_win_rate": sig["rate"],
        "p_value": sig["p_value"],
        "significant": sig["significant"],
    }


class PairwiseService:
    """Runs a head-to-head pairwise comparison of two completed eval runs."""

    def __init__(self, db: AsyncSession, judge: LLMJudge | None = None) -> None:
        self.db = db
        self.judge = judge or LLMJudge()

    async def _results(self, run_id: uuid.UUID) -> dict[int, EvalResult]:
        rows = (
            await self.db.scalars(select(EvalResult).where(EvalResult.run_id == run_id))
        ).all()
        return {r.row_index: r for r in rows}

    async def compare_runs(
        self,
        run_a: EvalRun,
        run_b: EvalRun,
        *,
        criterion: str = "overall quality, correctness, and helpfulness",
        max_rows: int = 50,
    ) -> dict[str, object]:
        """Judge run A vs run B on the rows they share (capped at ``max_rows``)."""
        results_a = await self._results(run_a.id)
        results_b = await self._results(run_b.id)
        shared = sorted(set(results_a) & set(results_b))[:max_rows]

        items: list[PairwiseItem] = []
        for idx in shared:
            ra, rb = results_a[idx], results_b[idx]
            verdict = await self.judge.judge_pairwise(
                input_text=ra.input,
                output_a=ra.actual_output,
                output_b=rb.actual_output,
                context=ra.context,
                expected_output=ra.expected_output,
                criterion=criterion,
            )
            items.append(
                PairwiseItem(
                    row_index=idx,
                    input=ra.input,
                    winner=verdict["winner"],
                    position_bias=bool(verdict.get("position_bias")),
                    reason=str(verdict.get("reason") or ""),
                )
            )

        summary = aggregate_pairwise([i.winner for i in items])
        summary["position_bias_count"] = sum(1 for i in items if i.position_bias)
        return {
            "run_a_id": str(run_a.id),
            "run_b_id": str(run_b.id),
            "criterion": criterion,
            "compared_rows": len(items),
            "summary": summary,
            "items": [
                {
                    "row_index": i.row_index,
                    "input": i.input[:280],
                    "winner": i.winner,
                    "position_bias": i.position_bias,
                    "reason": i.reason,
                }
                for i in items
            ],
        }
