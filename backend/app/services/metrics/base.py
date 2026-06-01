"""Abstract metric interface for the eval pipeline.

A metric scores a single (dataset row, model completion) pair against the
suite's ``metric_config`` thresholds and returns a :class:`MetricScore`. Phase 4
ships three deterministic metrics (latency, cost, answer relevance); LLM-as-judge
metrics arrive in Phase 5.
"""

from __future__ import annotations

import abc
from dataclasses import dataclass, field
from typing import Any

from app.services.llm_client import LLMCompletionResult


@dataclass
class MetricScore:
    score: float
    passed: bool
    reason: str
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "score": self.score,
            "passed": self.passed,
            "reason": self.reason,
            "metadata": self.metadata,
        }


class Metric(abc.ABC):
    """Base class for all metrics."""

    #: Stable identifier used in suite ``metrics`` lists and result JSON.
    name: str

    @abc.abstractmethod
    async def score(
        self,
        row: dict[str, Any],
        completion: LLMCompletionResult,
        config: dict[str, Any],
    ) -> MetricScore:
        """Score one row. ``config`` is the suite's ``metric_config`` dict."""
        raise NotImplementedError
