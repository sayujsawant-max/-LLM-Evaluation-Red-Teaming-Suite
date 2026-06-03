"""Tests for the two-proportion significance helpers."""

from __future__ import annotations

from app.services.significance import two_proportion_test, wilson_interval


def test_wilson_interval_basic() -> None:
    low, high = wilson_interval(50, 100)
    assert 0.0 <= low < 0.5 < high <= 1.0
    # Degenerate n=0.
    assert wilson_interval(0, 0) == (0.0, 0.0)


def test_large_clear_difference_is_significant() -> None:
    # 90/100 vs 50/100 — a big, real gap.
    result = two_proportion_test(90, 100, 50, 100)
    assert result is not None
    assert result.diff < 0  # b worse than a
    assert result.p_value < 0.05
    assert result.significant is True


def test_tiny_difference_not_significant() -> None:
    # 51/100 vs 50/100 — well within noise.
    result = two_proportion_test(51, 100, 50, 100)
    assert result is not None
    assert result.significant is False
    assert result.p_value > 0.05


def test_identical_proportions_degenerate() -> None:
    result = two_proportion_test(100, 100, 100, 100)
    assert result is not None
    assert result.z == 0.0
    assert result.p_value == 1.0
    assert result.significant is False


def test_zero_n_returns_none() -> None:
    assert two_proportion_test(0, 0, 5, 10) is None
