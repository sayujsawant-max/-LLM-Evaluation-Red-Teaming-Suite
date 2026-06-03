"""Lightweight statistical-significance helpers for run comparisons.

Comparing two eval runs by raw delta invites over-claiming on noise. For the
pass-rate metric (a proportion of pass/fail rows) we can do better with a
two-proportion z-test plus Wilson confidence intervals — enough to answer "is
run B *actually* better, or is this within noise?" without a heavy stats
dependency. Pure functions; uses only ``math`` from the stdlib.
"""

from __future__ import annotations

import math
from dataclasses import dataclass


# Standard normal CDF via the error function (no scipy dependency).
def _normal_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def wilson_interval(successes: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Wilson score interval for a binomial proportion (default 95%)."""
    if n <= 0:
        return (0.0, 0.0)
    p = successes / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    margin = (z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n)) / denom
    return (max(0.0, center - margin), min(1.0, center + margin))


@dataclass
class ProportionComparison:
    rate_a: float
    rate_b: float
    diff: float  # rate_b - rate_a
    ci_a: tuple[float, float]
    ci_b: tuple[float, float]
    z: float
    p_value: float
    significant: bool  # at alpha = 0.05 (two-sided)
    n_a: int
    n_b: int

    def as_dict(self) -> dict[str, object]:
        return {
            "rate_a": round(self.rate_a, 4),
            "rate_b": round(self.rate_b, 4),
            "diff": round(self.diff, 4),
            "ci_a": [round(self.ci_a[0], 4), round(self.ci_a[1], 4)],
            "ci_b": [round(self.ci_b[0], 4), round(self.ci_b[1], 4)],
            "z": round(self.z, 4),
            "p_value": round(self.p_value, 4),
            "significant": self.significant,
            "n_a": self.n_a,
            "n_b": self.n_b,
        }


def binomial_test_vs_half(
    successes: int, n: int, alpha: float = 0.05
) -> dict[str, object]:
    """Normal-approx two-sided test that a proportion differs from 0.5.

    Used for pairwise win-rates over decisive comparisons (ties excluded):
    "is A's win-rate meaningfully above/below 50%, or just coin-flip noise?"
    """
    if n <= 0:
        return {"n": 0, "rate": None, "z": None, "p_value": None, "significant": False}
    rate = successes / n
    se = math.sqrt(0.25 / n)
    z = (rate - 0.5) / se if se else 0.0
    p_value = 2.0 * (1.0 - _normal_cdf(abs(z)))
    return {
        "n": n,
        "rate": round(rate, 4),
        "z": round(z, 4),
        "p_value": round(p_value, 4),
        "significant": p_value < alpha,
    }


def two_proportion_test(
    successes_a: int, n_a: int, successes_b: int, n_b: int, alpha: float = 0.05
) -> ProportionComparison | None:
    """Two-sided two-proportion z-test. Returns ``None`` if either n is 0."""
    if n_a <= 0 or n_b <= 0:
        return None
    rate_a = successes_a / n_a
    rate_b = successes_b / n_b
    pooled = (successes_a + successes_b) / (n_a + n_b)
    se = math.sqrt(pooled * (1 - pooled) * (1 / n_a + 1 / n_b))
    if se == 0:
        # Identical, degenerate proportions (e.g. both 0% or both 100%).
        z = 0.0
        p_value = 1.0
    else:
        z = (rate_b - rate_a) / se
        p_value = 2.0 * (1.0 - _normal_cdf(abs(z)))
    return ProportionComparison(
        rate_a=rate_a,
        rate_b=rate_b,
        diff=rate_b - rate_a,
        ci_a=wilson_interval(successes_a, n_a),
        ci_b=wilson_interval(successes_b, n_b),
        z=z,
        p_value=p_value,
        significant=p_value < alpha,
        n_a=n_a,
        n_b=n_b,
    )
