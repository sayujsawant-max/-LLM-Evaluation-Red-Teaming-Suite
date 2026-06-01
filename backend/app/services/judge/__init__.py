"""LLM-as-judge subsystem (Phase 5).

Provides a provider-agnostic judge model abstraction used by the judge-based
metrics (hallucination, factuality, toxicity, refusal correctness). The judge
model is configured independently of the evaluated provider.
"""

from app.services.judge.base import (
    JudgeCriterion,
    JudgeRequest,
    JudgeResponse,
)
from app.services.judge.llm_judge import LLMJudge

__all__ = ["JudgeCriterion", "JudgeRequest", "JudgeResponse", "LLMJudge"]
