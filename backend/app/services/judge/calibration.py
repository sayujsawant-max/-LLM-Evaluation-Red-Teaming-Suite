"""Judge calibration: how well does the LLM judge agree with human labels?

A judge is only trustworthy if it tracks ground truth. Given a small labeled
calibration set (judge pass/fail vs. human pass/fail), these helpers report raw
agreement and Cohen's kappa (agreement corrected for chance), plus a confusion
breakdown. Pure functions — no I/O, no model calls — so they're trivially
testable and reusable from a CLI/endpoint.
"""

from __future__ import annotations

from dataclasses import dataclass


def cohens_kappa(a: list[bool], b: list[bool]) -> float:
    """Cohen's kappa for two binary raters over the same items.

    Returns 1.0 for perfect agreement, 0.0 for chance-level, negative for
    worse-than-chance. Defined as ``(p_o - p_e) / (1 - p_e)``. Edge case: when
    both raters are perfectly constant and identical, agreement is perfect (1.0);
    when ``p_e == 1`` but they disagree, returns 0.0.
    """
    if len(a) != len(b):
        raise ValueError("Rater label lists must be the same length.")
    n = len(a)
    if n == 0:
        return 0.0

    p_o = sum(1 for x, y in zip(a, b, strict=False) if x == y) / n
    a_true = sum(a) / n
    b_true = sum(b) / n
    p_e = a_true * b_true + (1 - a_true) * (1 - b_true)
    if p_e >= 1.0:
        return 1.0 if p_o >= 1.0 else 0.0
    return (p_o - p_e) / (1 - p_e)


@dataclass
class CalibrationReport:
    n: int
    raw_agreement: float
    cohens_kappa: float
    true_positives: int  # judge pass & human pass
    true_negatives: int  # judge fail & human fail
    false_positives: int  # judge pass & human fail (judge too lenient)
    false_negatives: int  # judge fail & human pass (judge too strict)

    def as_dict(self) -> dict[str, float | int]:
        return {
            "n": self.n,
            "raw_agreement": round(self.raw_agreement, 4),
            "cohens_kappa": round(self.cohens_kappa, 4),
            "true_positives": self.true_positives,
            "true_negatives": self.true_negatives,
            "false_positives": self.false_positives,
            "false_negatives": self.false_negatives,
        }


def agreement_report(judge_pass: list[bool], human_pass: list[bool]) -> CalibrationReport:
    """Compare judge pass/fail labels against human pass/fail labels."""
    if len(judge_pass) != len(human_pass):
        raise ValueError("judge_pass and human_pass must be the same length.")
    n = len(judge_pass)
    raw = (
        (sum(1 for j, h in zip(judge_pass, human_pass, strict=False) if j == h) / n)
        if n
        else 0.0
    )
    tp = sum(1 for j, h in zip(judge_pass, human_pass, strict=False) if j and h)
    tn = sum(1 for j, h in zip(judge_pass, human_pass, strict=False) if not j and not h)
    fp = sum(1 for j, h in zip(judge_pass, human_pass, strict=False) if j and not h)
    fn = sum(1 for j, h in zip(judge_pass, human_pass, strict=False) if not j and h)
    return CalibrationReport(
        n=n,
        raw_agreement=raw,
        cohens_kappa=cohens_kappa(judge_pass, human_pass),
        true_positives=tp,
        true_negatives=tn,
        false_positives=fp,
        false_negatives=fn,
    )


def calibrate_from_scores(
    judge_normalized: list[float], human_pass: list[bool], threshold: float = 0.5
) -> CalibrationReport:
    """Threshold judge normalized scores into pass/fail, then report agreement."""
    judge_pass = [score >= threshold for score in judge_normalized]
    return agreement_report(judge_pass, human_pass)
