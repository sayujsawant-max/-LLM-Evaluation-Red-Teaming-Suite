"""Tests for judge self-consistency sampling and calibration utilities."""

from __future__ import annotations

import itertools

import pytest

from app.config import settings
from app.services.judge import calibration
from app.services.judge import llm_judge as judge_mod
from app.services.judge.base import JudgeRequest
from app.services.judge.llm_judge import LLMJudge


def _request() -> JudgeRequest:
    return JudgeRequest(
        metric_name="factuality", input="q", actual_output="a", expected_output="a"
    )


# --------------------------------------------------------------------------- #
# Self-consistency
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_single_sample_is_unchanged(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "JUDGE_SELF_CONSISTENCY_SAMPLES", 1)

    async def fake(**kwargs):
        return {"choices": [{"message": {"content": '{"score": 5, "reason": "ok"}'}}]}

    monkeypatch.setattr(judge_mod, "_acompletion", fake)
    resp = await LLMJudge().judge(_request())
    assert resp.normalized_score == 1.0
    assert "self_consistency" not in resp.metadata  # no aggregation for N=1


@pytest.mark.asyncio
async def test_self_consistency_aggregates_median_and_spread(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "JUDGE_SELF_CONSISTENCY_SAMPLES", 5)
    # Scores 1,3,5,3,5 → normalized 0,0.5,1,0.5,1 → median 0.5, with spread.
    scores = itertools.cycle([1, 3, 5, 3, 5])

    async def fake(**kwargs):
        s = next(scores)
        return {"choices": [{"message": {"content": f'{{"score": {s}, "reason": "r"}}'}}]}

    monkeypatch.setattr(judge_mod, "_acompletion", fake)
    resp = await LLMJudge().judge(_request())

    sc = resp.metadata["self_consistency"]
    assert sc["samples"] == 5
    assert sc["ok_samples"] == 5
    assert resp.normalized_score == 0.5  # median of [0,0.5,1,0.5,1]
    assert sc["std"] > 0.0
    assert 0.0 <= sc["pass_agreement"] <= 1.0


@pytest.mark.asyncio
async def test_self_consistency_all_failures_returns_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "JUDGE_SELF_CONSISTENCY_SAMPLES", 3)

    async def boom(**kwargs):
        raise RuntimeError("judge down")

    monkeypatch.setattr(judge_mod, "_acompletion", boom)
    resp = await LLMJudge().judge(_request())
    assert not resp.ok
    assert resp.normalized_score == 0.0


# --------------------------------------------------------------------------- #
# Calibration
# --------------------------------------------------------------------------- #
def test_cohens_kappa_perfect_and_chance() -> None:
    # Perfect agreement.
    assert calibration.cohens_kappa([True, False, True], [True, False, True]) == 1.0
    # Total disagreement on a balanced split → negative kappa.
    disagree = calibration.cohens_kappa(
        [True, True, False, False], [False, False, True, True]
    )
    assert disagree < 0


def test_agreement_report_confusion_counts() -> None:
    judge = [True, True, False, False]
    human = [True, False, False, True]
    report = calibration.agreement_report(judge, human)
    assert report.n == 4
    assert report.true_positives == 1
    assert report.true_negatives == 1
    assert report.false_positives == 1  # judge lenient
    assert report.false_negatives == 1  # judge strict
    assert report.raw_agreement == 0.5


def test_calibrate_from_scores_thresholds() -> None:
    report = calibration.calibrate_from_scores(
        judge_normalized=[0.9, 0.2, 0.6, 0.1],
        human_pass=[True, False, True, False],
        threshold=0.5,
    )
    assert report.n == 4
    assert report.raw_agreement == 1.0
    assert report.cohens_kappa == 1.0


def test_kappa_length_mismatch_raises() -> None:
    with pytest.raises(ValueError):
        calibration.cohens_kappa([True], [True, False])
