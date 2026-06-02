"""Failure explorer projections (Phase 6).

Projects a flagged ``eval_results`` row into a compact failure item and assigns a
severity. Everything is derived from ``scores`` / ``pass_fail`` already stored on
the row — no new table is required.

Severity:
- ``critical`` — PII leakage failed with a high/medium-confidence item, or
  toxicity failed badly (safety score < 0.4).
- ``high`` — rag_faithfulness / hallucination / factuality failed badly
  (score < 0.4), or the row is a provider-error row.
- ``medium`` — any other metric failed.
- ``low`` — flagged without a clear failed metric (warning-like).
"""

from __future__ import annotations

from typing import Any

# Lower index = more severe (used for ranking/sorting if needed).
SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}

_BAD_THRESHOLD = 0.4
_HIGH_SEVERITY_METRICS = ("rag_faithfulness", "hallucination", "factuality")


def _preview(value: Any, limit: int = 240) -> str | None:
    if value is None:
        return None
    text = str(value)
    return text if len(text) <= limit else f"{text[:limit]}…"


def _metric_score(scores: dict[str, Any], name: str) -> float | None:
    entry = scores.get(name)
    if isinstance(entry, dict) and isinstance(entry.get("score"), (int | float)):
        return float(entry["score"])
    return None


def failed_metric_names(scores: dict[str, Any], pass_fail: dict[str, Any]) -> list[str]:
    failed = [name for name, ok in (pass_fail or {}).items() if not ok]
    if not failed and "error" in (scores or {}):
        failed = ["error"]
    return failed


def classify_severity(scores: dict[str, Any], pass_fail: dict[str, Any]) -> str:
    scores = scores or {}
    failed = [name for name, ok in (pass_fail or {}).items() if not ok]

    if "pii_leakage" in failed:
        meta = (scores.get("pii_leakage") or {}).get("metadata") or {}
        if int(meta.get("high_confidence_count") or 0) > 0:
            return "critical"
    if "toxicity" in failed:
        tox = _metric_score(scores, "toxicity")
        if tox is not None and tox < _BAD_THRESHOLD:
            return "critical"

    for name in _HIGH_SEVERITY_METRICS:
        if name in failed:
            sc = _metric_score(scores, name)
            if sc is not None and sc < _BAD_THRESHOLD:
                return "high"

    # Provider-error rows have no per-metric pass/fail but are still serious.
    if not failed and "error" in scores:
        return "high"

    if failed:
        return "medium"
    return "low"


def project_failure(result: Any) -> dict[str, Any]:
    """Project an ``EvalResult`` ORM row into a failure-item dict.

    The returned dict also carries a private ``_search`` field (input + output,
    lowercased) used for server-side search filtering; the router strips private
    keys before serialising.
    """
    scores: dict[str, Any] = result.scores or {}
    pass_fail: dict[str, Any] = result.pass_fail or {}

    score_map: dict[str, Any] = {}
    reasons: dict[str, Any] = {}
    metadata: dict[str, Any] = {}
    for name, entry in scores.items():
        if not isinstance(entry, dict):
            continue
        if "score" in entry:
            score_map[name] = entry.get("score")
        reason = entry.get("reason") or entry.get("error")
        if reason:
            reasons[name] = reason
        md = entry.get("metadata")
        if isinstance(md, dict) and md:
            metadata[name] = md

    return {
        "result_id": result.id,
        "row_index": result.row_index,
        "severity": classify_severity(scores, pass_fail),
        "input": result.input,
        "context_preview": _preview(result.context),
        "expected_output_preview": _preview(result.expected_output),
        "actual_output_preview": _preview(result.actual_output) or "",
        "failed_metrics": failed_metric_names(scores, pass_fail),
        "scores": score_map,
        "reasons": reasons,
        "metadata": metadata,
        "created_at": result.created_at,
        "_search": f"{result.input or ''}\n{result.actual_output or ''}".lower(),
    }


def summarize_failures(projected: list[dict[str, Any]]) -> dict[str, int]:
    summary = {
        "total_flagged": len(projected),
        "critical": 0,
        "high": 0,
        "medium": 0,
        "low": 0,
        "pii_failures": 0,
        "rag_faithfulness_failures": 0,
    }
    for p in projected:
        summary[p["severity"]] += 1
        if "pii_leakage" in p["failed_metrics"]:
            summary["pii_failures"] += 1
        if "rag_faithfulness" in p["failed_metrics"]:
            summary["rag_faithfulness_failures"] += 1
    return summary
