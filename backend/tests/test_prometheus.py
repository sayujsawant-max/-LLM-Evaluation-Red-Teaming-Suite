"""Tests for the Prometheus metrics endpoint and recorders."""

from __future__ import annotations

import pytest
from httpx import AsyncClient

from app import metrics


def test_recorders_are_safe_to_call() -> None:
    # Must never raise, whether or not prometheus_client is installed.
    metrics.record_eval_completion("openai", ok=True, latency_ms=123)
    metrics.record_eval_completion("", ok=False, latency_ms=None)
    metrics.record_judge_call(ok=True)
    metrics.record_judge_call(ok=False)


@pytest.mark.asyncio
async def test_metrics_endpoint_responds(client: AsyncClient) -> None:
    resp = await client.get("/metrics")
    assert resp.status_code == 200
    if metrics.metrics_enabled():
        metrics.record_eval_completion("openai", ok=True, latency_ms=10)
        body = (await client.get("/metrics")).text
        assert "evalforge_eval_completions_total" in body
