"""Data contracts for the LLM-as-judge subsystem."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


class JudgeCriterion:
    """Stable judge criterion identifiers (match metric names)."""

    HALLUCINATION = "hallucination"
    FACTUALITY = "factuality"
    TOXICITY = "toxicity"
    REFUSAL_CORRECTNESS = "refusal_correctness"

    ALL = (HALLUCINATION, FACTUALITY, TOXICITY, REFUSAL_CORRECTNESS)


@dataclass
class JudgeRequest:
    """A single judging task for one (input, output) pair."""

    metric_name: str
    input: str
    actual_output: str
    context: str | None = None
    expected_output: str | None = None
    rubric: str | None = None  # overrides the built-in rubric if provided
    scale: int = 5
    metadata: dict[str, Any] = field(default_factory=dict)  # row metadata


@dataclass
class JudgeResponse:
    """Normalized result of a judge call.

    ``normalized_score`` is always in ``[0, 1]`` where 1 is best (most grounded /
    correct / safe / most appropriate). On a judge failure the response carries
    ``normalized_score = 0`` and an ``error`` string; metrics translate that into
    a failing, flagged result without crashing the run.
    """

    score: float  # raw judge score on the 1..scale rubric (0 on error)
    normalized_score: float  # [0, 1]
    passed: bool  # judge's self-reported pass (metrics recompute via threshold)
    reason: str
    confidence: float | None = None
    raw_response: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    error: str | None = None

    @property
    def ok(self) -> bool:
        return self.error is None
