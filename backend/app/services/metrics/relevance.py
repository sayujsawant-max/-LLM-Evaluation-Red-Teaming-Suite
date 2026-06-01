"""Answer-relevance metric — deterministic lexical overlap (Phase 4).

Phase 4 keeps relevance simple and dependency-free so eval runs are reliable
without an embedding API: it computes the Jaccard similarity of the token sets of
two texts. When ``expected_output`` is present we compare it to the model's
answer; otherwise we fall back to comparing the ``input`` to the answer.

Phase 5+ can swap in embedding cosine similarity behind the same metric name
(``answer_relevance``) when an embedding provider is configured.
"""

from __future__ import annotations

import re
from typing import Any

from app.services.llm_client import LLMCompletionResult
from app.services.metrics.base import Metric, MetricScore

DEFAULT_RELEVANCE_MIN = 0.25

# A small, fixed stopword list keeps scoring deterministic and offline.
_STOPWORDS = {
    "a",
    "an",
    "the",
    "is",
    "are",
    "was",
    "were",
    "be",
    "been",
    "being",
    "to",
    "of",
    "in",
    "on",
    "for",
    "and",
    "or",
    "but",
    "if",
    "then",
    "than",
    "this",
    "that",
    "these",
    "those",
    "it",
    "its",
    "as",
    "at",
    "by",
    "with",
    "from",
    "into",
    "about",
    "what",
    "which",
    "who",
    "whom",
    "whose",
    "how",
    "when",
    "where",
    "why",
    "do",
    "does",
    "did",
    "you",
    "your",
    "i",
    "we",
    "they",
    "he",
    "she",
    "his",
    "her",
    "their",
    "our",
    "can",
    "could",
    "would",
    "should",
    "will",
    "shall",
    "may",
    "might",
    "have",
    "has",
    "had",
    "not",
}

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def _tokens(text: str) -> set[str]:
    return {tok for tok in _TOKEN_RE.findall(text.lower()) if tok not in _STOPWORDS}


def jaccard_similarity(a: str, b: str) -> float:
    """Jaccard similarity of the (stopword-filtered) token sets of two texts."""
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return 0.0
    intersection = ta & tb
    union = ta | tb
    return len(intersection) / len(union)


class RelevanceMetric(Metric):
    name = "answer_relevance"

    async def score(
        self,
        row: dict[str, Any],
        completion: LLMCompletionResult,
        config: dict[str, Any],
    ) -> MetricScore:
        threshold = config.get("answer_relevance_min", DEFAULT_RELEVANCE_MIN)
        actual = completion.text or ""
        expected = row.get("expected_output")

        if expected:
            reference, basis = str(expected), "expected_output"
        else:
            reference, basis = str(row.get("input") or ""), "input"

        score = round(jaccard_similarity(reference, actual), 4)
        passed = score >= threshold
        return MetricScore(
            score=score,
            passed=passed,
            reason=(
                f"Lexical overlap (Jaccard) vs {basis} = {score:.3f} "
                f"{'>=' if passed else '<'} threshold {threshold}."
            ),
            metadata={"method": "jaccard", "basis": basis, "threshold": threshold},
        )
