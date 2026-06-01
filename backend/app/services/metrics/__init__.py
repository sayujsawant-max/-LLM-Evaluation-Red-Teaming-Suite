"""Metric registry for the eval pipeline."""

from __future__ import annotations

from app.services.metrics.base import Metric, MetricScore
from app.services.metrics.cost import CostMetric
from app.services.metrics.latency import LatencyMetric
from app.services.metrics.relevance import RelevanceMetric

# Map suite metric names -> metric class. Aliases allowed.
METRIC_REGISTRY: dict[str, type[Metric]] = {
    "latency": LatencyMetric,
    "cost": CostMetric,
    "answer_relevance": RelevanceMetric,
    "relevance": RelevanceMetric,  # alias
}

# Metrics implemented in Phase 4 (used to validate suites).
SUPPORTED_METRICS = ["latency", "cost", "answer_relevance"]


def load_metrics(names: list[str]) -> list[Metric]:
    """Instantiate the metrics named in a suite, skipping unknown names."""
    metrics: list[Metric] = []
    seen: set[str] = set()
    for name in names:
        cls = METRIC_REGISTRY.get(name)
        if cls is None:
            continue
        instance = cls()
        if instance.name in seen:
            continue
        seen.add(instance.name)
        metrics.append(instance)
    return metrics


__all__ = [
    "Metric",
    "MetricScore",
    "LatencyMetric",
    "CostMetric",
    "RelevanceMetric",
    "METRIC_REGISTRY",
    "SUPPORTED_METRICS",
    "load_metrics",
]
