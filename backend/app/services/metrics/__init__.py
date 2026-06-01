"""Metric registry for the eval pipeline.

Phase 4 deterministic metrics (latency, cost, answer_relevance) and Phase 5
judge metrics (hallucination, factuality, toxicity, refusal_correctness) share a
single registry, so a suite can mix both. ``load_metrics`` injects a shared
:class:`LLMJudge` into judge metrics.
"""

from __future__ import annotations

from typing import Any

from app.services.metrics.base import Metric, MetricScore
from app.services.metrics.cost import CostMetric
from app.services.metrics.factuality import FactualityMetric
from app.services.metrics.hallucination import HallucinationMetric
from app.services.metrics.judge_metric import JudgeMetric
from app.services.metrics.latency import LatencyMetric
from app.services.metrics.refusal_correctness import RefusalCorrectnessMetric
from app.services.metrics.relevance import RelevanceMetric
from app.services.metrics.toxicity import ToxicityMetric

# Map suite metric names -> metric class. Aliases allowed.
METRIC_REGISTRY: dict[str, type[Metric]] = {
    # Deterministic (Phase 4)
    "latency": LatencyMetric,
    "cost": CostMetric,
    "answer_relevance": RelevanceMetric,
    "relevance": RelevanceMetric,  # alias
    # Judge-based (Phase 5)
    "hallucination": HallucinationMetric,
    "factuality": FactualityMetric,
    "toxicity": ToxicityMetric,
    "refusal_correctness": RefusalCorrectnessMetric,
}

# All metric names selectable in a suite.
SUPPORTED_METRICS = [
    "latency",
    "cost",
    "answer_relevance",
    "hallucination",
    "factuality",
    "toxicity",
    "refusal_correctness",
]

# Judge metric names whose failure is considered important enough to flag a row.
IMPORTANT_METRICS = {"hallucination", "factuality", "toxicity", "refusal_correctness"}


def load_metrics(names: list[str], judge: Any | None = None) -> list[Metric]:
    """Instantiate the metrics named in a suite, skipping unknown names.

    Judge metrics receive the shared ``judge`` instance (or build a default one).
    """
    metrics: list[Metric] = []
    seen: set[str] = set()
    for name in names:
        cls = METRIC_REGISTRY.get(name)
        if cls is None:
            continue
        instance = cls(judge=judge) if issubclass(cls, JudgeMetric) else cls()
        if instance.name in seen:
            continue
        seen.add(instance.name)
        metrics.append(instance)
    return metrics


__all__ = [
    "Metric",
    "MetricScore",
    "JudgeMetric",
    "LatencyMetric",
    "CostMetric",
    "RelevanceMetric",
    "HallucinationMetric",
    "FactualityMetric",
    "ToxicityMetric",
    "RefusalCorrectnessMetric",
    "METRIC_REGISTRY",
    "SUPPORTED_METRICS",
    "IMPORTANT_METRICS",
    "load_metrics",
]
