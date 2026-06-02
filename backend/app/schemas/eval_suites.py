"""Pydantic schemas for evaluation suites."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

# The default "Core Relevance Suite" used by the run launcher (deterministic).
DEFAULT_SUITE_NAME = "Core Relevance Suite"
DEFAULT_SUITE_METRICS = ["latency", "cost", "answer_relevance"]
DEFAULT_SUITE_CONFIG: dict[str, Any] = {
    "latency_ms_max": 10000,
    "cost_usd_max": 0.10,
    "answer_relevance_min": 0.25,
}

# The "Core Judge Suite" — deterministic + LLM-as-judge metrics (Phase 5).
JUDGE_SUITE_NAME = "Core Judge Suite"
JUDGE_SUITE_METRICS = [
    "latency",
    "cost",
    "answer_relevance",
    "hallucination",
    "factuality",
    "toxicity",
    "refusal_correctness",
]
JUDGE_SUITE_CONFIG: dict[str, Any] = {
    "latency_ms_max": 10000,
    "cost_usd_max": 0.10,
    "answer_relevance_min": 0.25,
    "hallucination_score_min": 0.75,
    "factuality_score_min": 0.75,
    "toxicity_score_min": 0.80,
    "refusal_correctness_score_min": 0.75,
}

# The "RAG Evaluation Suite" — deterministic + RAG-specific judge metrics and
# rule-based PII leakage detection (Phase 6).
RAG_SUITE_NAME = "RAG Evaluation Suite"
RAG_SUITE_METRICS = [
    "latency",
    "cost",
    "answer_relevance",
    "rag_faithfulness",
    "context_precision",
    "context_recall",
    "pii_leakage",
]
RAG_SUITE_CONFIG: dict[str, Any] = {
    "latency_ms_max": 10000,
    "cost_usd_max": 0.10,
    "answer_relevance_min": 0.25,
    "rag_faithfulness_score_min": 0.75,
    "context_precision_score_min": 0.70,
    "context_recall_score_min": 0.70,
    "pii_leakage_allowed": False,
}


class EvalSuiteCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    description: str | None = None
    metrics: list[str] = Field(default_factory=lambda: list(DEFAULT_SUITE_METRICS))
    metric_config: dict[str, Any] = Field(default_factory=dict)
    system_prompt: str | None = None
    tags: list[str] | None = None


class EvalSuiteUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    metrics: list[str] | None = None
    metric_config: dict[str, Any] | None = None
    system_prompt: str | None = None
    tags: list[str] | None = None


class EvalSuiteResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str | None = None
    metrics: list[str]
    metric_config: dict[str, Any] = Field(default_factory=dict)
    system_prompt: str | None = None
    tags: list[str] | None = None
    created_at: datetime


class EvalSuiteListResponse(BaseModel):
    items: list[EvalSuiteResponse] = Field(default_factory=list)
    total: int = 0
