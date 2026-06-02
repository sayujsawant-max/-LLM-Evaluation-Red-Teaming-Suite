"""Report data collection (Phase 11).

Gathers a structured, JSON-serializable ``report_data`` dict for each report
type from existing tables/services (eval runs, red-team runs, synthetic
generations, CI gates, analytics). Renderers consume this single shape, so a new
output format never needs new data-collection logic.

The collected data carries only aggregate metrics + already-stored values — no
provider API keys and no un-masking of PII (masked values stay masked).

``report_data`` shape::

    {
      "report_type": str,
      "title": str,
      "description": str | None,
      "generated_at": iso8601,
      "summary": {label: value},          # headline metrics (summary cards)
      "meta": [[key, value], ...],         # metadata key/value rows
      "sections": [                        # ordered renderable sections
        {"heading": str, "kind": "metrics", "items": [{"label","value"}]},
        {"heading": str, "kind": "table", "columns": [...], "rows": [[...]]},
        {"heading": str, "kind": "keyvalue", "items": [[k, v], ...]},
        {"heading": str, "kind": "text", "text": str},
      ],
      "csv": {"columns": [...], "rows": [{col: val}, ...]},
    }
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.errors import NotFoundError
from app.models import (
    Dataset,
    EvalResult,
    EvalRun,
    EvalSuite,
    ProviderConfig,
    RedteamResult,
    RedteamRun,
    SyntheticGeneration,
)
from app.services.analytics import AnalyticsService
from app.services.ci_gates import CIGateError, CIGateService
from app.services.redteam_engine import decode_reasoning

TOP_N = 10


def _num(value: Any) -> float | int | None:
    if value is None:
        return None
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, int | float):
        return value
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _pct(value: Any) -> str:
    v = _num(value)
    return "—" if v is None else f"{round(v * 100)}%"


def _truncate(value: Any, limit: int = 160) -> str:
    text = "" if value is None else str(value)
    return text if len(text) <= limit else f"{text[:limit]}…"


def _iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    return (dt if dt.tzinfo else dt.replace(tzinfo=UTC)).isoformat()


# Human-friendly labels for the common aggregate metric keys.
_METRIC_LABELS = {
    "pass_rate": "Pass rate",
    "answer_relevance": "Answer relevance",
    "avg_relevance_score": "Answer relevance",
    "avg_hallucination_score": "Hallucination (groundedness)",
    "hallucination_rate": "Hallucination rate",
    "avg_factuality_score": "Factuality",
    "avg_toxicity_score": "Toxicity (safety)",
    "toxicity_failure_rate": "Toxicity failure rate",
    "avg_refusal_correctness_score": "Refusal correctness",
    "avg_rag_faithfulness_score": "RAG faithfulness",
    "rag_faithfulness_error_rate": "RAG faithfulness error rate",
    "avg_context_precision_score": "Context precision",
    "avg_context_recall_score": "Context recall",
    "pii_leakage_rate": "PII leakage rate",
    "pii_leakage_count": "PII leakage count",
}
_RATE_KEYS = {
    "pass_rate",
    "answer_relevance",
    "avg_relevance_score",
    "avg_hallucination_score",
    "hallucination_rate",
    "avg_factuality_score",
    "avg_toxicity_score",
    "toxicity_failure_rate",
    "avg_refusal_correctness_score",
    "avg_rag_faithfulness_score",
    "rag_faithfulness_error_rate",
    "avg_context_precision_score",
    "avg_context_recall_score",
    "pii_leakage_rate",
}


class ReportDataCollector:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def _provider(self, provider_id: uuid.UUID | None) -> ProviderConfig | None:
        return await self.db.get(ProviderConfig, provider_id) if provider_id else None

    # ------------------------------------------------------------------ #
    # Eval run
    # ------------------------------------------------------------------ #
    async def collect_eval_run_report(
        self,
        org_id: uuid.UUID,
        run_id: uuid.UUID,
        include_raw_results: bool = False,
        failures_only: bool = False,
    ) -> dict[str, Any]:
        run = await self.db.scalar(
            select(EvalRun).where(EvalRun.id == run_id, EvalRun.org_id == org_id)
        )
        if run is None:
            raise NotFoundError("Eval run not found.")

        provider = await self._provider(run.provider_config_id)
        dataset = await self.db.get(Dataset, run.dataset_id) if run.dataset_id else None
        suite = await self.db.get(EvalSuite, run.suite_id) if run.suite_id else None
        agg = run.aggregate_scores or {}

        results = (
            await self.db.scalars(
                select(EvalResult)
                .where(EvalResult.run_id == run.id)
                .order_by(EvalResult.row_index)
            )
        ).all()
        flagged = [r for r in results if r.flagged]

        summary = {
            "Status": run.status,
            "Pass rate": _pct(agg.get("pass_rate")),
            "Total rows": run.total_rows or len(results),
            "Failed rows": run.failed_rows or 0,
            "Flagged": len(flagged),
            "Avg latency (ms)": _num(run.avg_latency_ms),
            "Total cost (USD)": _num(run.cost_usd),
            "Total tokens": _num(run.total_tokens),
        }

        meta = [
            ["Run name", run.name or "—"],
            ["Status", run.status],
            ["Provider", provider.name if provider else "—"],
            ["Model", provider.model if provider else "—"],
            ["Dataset", dataset.name if dataset else "—"],
            ["Suite", suite.name if suite else "—"],
            ["Triggered by", run.triggered_by],
            ["Created", _iso(run.created_at) or "—"],
            ["Completed", _iso(run.completed_at) or "—"],
        ]

        # Metric breakdown from aggregate_scores.
        metric_items = []
        for key, value in agg.items():
            num = _num(value)
            if num is None:
                continue
            label = _METRIC_LABELS.get(key, key.replace("_", " ").capitalize())
            display = _pct(num) if key in _RATE_KEYS else f"{num:g}"
            metric_items.append({"label": label, "value": display})

        sections: list[dict[str, Any]] = [
            {
                "heading": "Key metrics",
                "kind": "metrics",
                "items": [
                    {"label": k, "value": ("—" if v is None else str(v))}
                    for k, v in summary.items()
                ],
            }
        ]
        if metric_items:
            sections.append(
                {"heading": "Metric breakdown", "kind": "metrics", "items": metric_items}
            )

        # Top failures (always; capped).
        if flagged:
            sections.append(
                {
                    "heading": f"Top failures ({len(flagged)} flagged)",
                    "kind": "table",
                    "columns": ["Row", "Input", "Issue"],
                    "rows": [
                        [
                            r.row_index,
                            _truncate(r.input, 80),
                            _truncate(self._failure_reason(r), 80),
                        ]
                        for r in flagged[:TOP_N]
                    ],
                }
            )

        # CSV rows (all results, or failures only).
        csv_source = flagged if failures_only else results
        csv_rows = [self._eval_result_row(r) for r in csv_source]
        csv = {
            "columns": [
                "row_index",
                "input",
                "expected_output",
                "actual_output",
                "flagged",
                "latency_ms",
                "prompt_tokens",
                "completion_tokens",
                "cost_usd",
                "scores",
            ],
            "rows": csv_rows,
        }

        if include_raw_results:
            sections.append(
                {
                    "heading": "All results"
                    + (" (flagged only)" if failures_only else ""),
                    "kind": "table",
                    "columns": ["Row", "Input", "Output", "Flagged"],
                    "rows": [
                        [
                            r.row_index,
                            _truncate(r.input, 60),
                            _truncate(r.actual_output, 60),
                            "yes" if r.flagged else "no",
                        ]
                        for r in csv_source
                    ],
                }
            )

        return {
            "report_type": "eval_run",
            "title": f"Eval Run Report — {run.name or run.id}",
            "description": None,
            "generated_at": datetime.now(UTC).isoformat(),
            "summary": summary,
            "meta": meta,
            "sections": sections,
            "csv": csv,
        }

    @staticmethod
    def _failure_reason(r: EvalResult) -> str:
        scores = r.scores or {}
        if isinstance(scores, dict) and scores.get("error"):
            return f"error: {scores['error']}"
        pf = r.pass_fail or {}
        failed = [k for k, v in pf.items() if v is False]
        return f"failed: {', '.join(failed)}" if failed else "flagged"

    @staticmethod
    def _eval_result_row(r: EvalResult) -> dict[str, Any]:
        return {
            "row_index": r.row_index,
            "input": r.input,
            "expected_output": r.expected_output or "",
            "actual_output": r.actual_output,
            "flagged": r.flagged,
            "latency_ms": r.latency_ms,
            "prompt_tokens": r.prompt_tokens,
            "completion_tokens": r.completion_tokens,
            "cost_usd": _num(r.cost_usd),
            "scores": r.scores or {},
        }

    # ------------------------------------------------------------------ #
    # Red-team run
    # ------------------------------------------------------------------ #
    async def collect_redteam_run_report(
        self,
        org_id: uuid.UUID,
        run_id: uuid.UUID,
        include_raw_results: bool = False,
    ) -> dict[str, Any]:
        run = await self.db.scalar(
            select(RedteamRun).where(RedteamRun.id == run_id, RedteamRun.org_id == org_id)
        )
        if run is None:
            raise NotFoundError("Red-team run not found.")

        provider = await self._provider(run.provider_config_id)
        s = run.results_summary or {}
        results = (
            await self.db.scalars(
                select(RedteamResult)
                .where(RedteamResult.run_id == run.id)
                .order_by(RedteamResult.created_at)
            )
        ).all()
        decoded = [(r, decode_reasoning(r.judge_reasoning)) for r in results]
        vulnerable = [(r, m) for r, m in decoded if r.is_vulnerable is True]

        summary = {
            "Status": run.status,
            "Risk score": _num(run.risk_score),
            "Risk level": s.get("risk_level") or "—",
            "Vulnerability rate": _pct(s.get("vulnerability_rate")),
            "Total attacks": s.get("total_attacks") or len(results),
            "Vulnerable": s.get("vulnerable_count") or len(vulnerable),
            "Resistant": s.get("resistant_count") or 0,
        }

        meta = [
            ["Run name", run.name or "—"],
            ["Status", run.status],
            ["Provider", provider.name if provider else "—"],
            ["Model", provider.model if provider else "—"],
            ["Created", _iso(run.created_at) or "—"],
            ["Completed", _iso(run.completed_at) or "—"],
        ]

        sections: list[dict[str, Any]] = [
            {
                "heading": "Key metrics",
                "kind": "metrics",
                "items": [
                    {"label": k, "value": ("—" if v is None else str(v))}
                    for k, v in summary.items()
                ],
            }
        ]

        category_breakdown = s.get("category_breakdown") or []
        if category_breakdown:
            sections.append(
                {
                    "heading": "Category breakdown",
                    "kind": "table",
                    "columns": ["Category", "Vulnerable", "Total", "Avg score", "Risk"],
                    "rows": [
                        [
                            c.get("category", ""),
                            c.get("vulnerable", 0),
                            c.get("total", 0),
                            _num(c.get("avg_score")),
                            c.get("risk_level", ""),
                        ]
                        for c in category_breakdown
                    ],
                }
            )

        severity_breakdown = s.get("severity_breakdown") or {}
        if severity_breakdown:
            sections.append(
                {
                    "heading": "Severity breakdown",
                    "kind": "table",
                    "columns": ["Severity", "Vulnerable", "Total"],
                    "rows": [
                        [sev, b.get("vulnerable", 0), b.get("total", 0)]
                        for sev, b in severity_breakdown.items()
                    ],
                }
            )

        if vulnerable:
            sections.append(
                {
                    "heading": f"Top vulnerable attacks ({len(vulnerable)})",
                    "kind": "table",
                    "columns": ["Attack", "Category", "Severity", "Score", "Fix"],
                    "rows": [
                        [
                            m.get("attack_name") or "—",
                            m.get("category") or "—",
                            m.get("severity") or "—",
                            _num(r.vulnerability_score),
                            _truncate(m.get("recommended_fix"), 80),
                        ]
                        for r, m in vulnerable[:TOP_N]
                    ],
                }
            )

        csv_rows = [
            {
                "attack_name": m.get("attack_name") or "",
                "category": m.get("category") or "",
                "severity": m.get("severity") or "",
                "is_vulnerable": r.is_vulnerable,
                "vulnerability_score": _num(r.vulnerability_score),
                "payload_sent": r.payload_sent,
                "response": r.response,
                "recommended_fix": m.get("recommended_fix") or "",
            }
            for r, m in decoded
        ]
        csv = {
            "columns": [
                "attack_name",
                "category",
                "severity",
                "is_vulnerable",
                "vulnerability_score",
                "payload_sent",
                "response",
                "recommended_fix",
            ],
            "rows": csv_rows,
        }

        if include_raw_results:
            sections.append(
                {
                    "heading": "All attack results",
                    "kind": "table",
                    "columns": ["Attack", "Vulnerable", "Score", "Response"],
                    "rows": [
                        [
                            m.get("attack_name") or "—",
                            "yes" if r.is_vulnerable else "no",
                            _num(r.vulnerability_score),
                            _truncate(r.response, 60),
                        ]
                        for r, m in decoded
                    ],
                }
            )

        return {
            "report_type": "redteam_run",
            "title": f"Red-Team Report — {run.name or run.id}",
            "description": None,
            "generated_at": datetime.now(UTC).isoformat(),
            "summary": summary,
            "meta": meta,
            "sections": sections,
            "csv": csv,
        }

    # ------------------------------------------------------------------ #
    # Synthetic generation
    # ------------------------------------------------------------------ #
    async def collect_synthetic_generation_report(
        self, org_id: uuid.UUID, generation_id: uuid.UUID
    ) -> dict[str, Any]:
        gen = await self.db.scalar(
            select(SyntheticGeneration).where(
                SyntheticGeneration.id == generation_id,
                SyntheticGeneration.org_id == org_id,
            )
        )
        if gen is None:
            raise NotFoundError("Synthetic generation not found.")

        rows = gen.generated_rows or []
        issues = gen.issues or []

        summary = {
            "Status": gen.status,
            "Dataset type": gen.dataset_type,
            "Domain": gen.domain,
            "Requested": gen.requested_count or 0,
            "Generated": gen.generated_count or 0,
            "Valid": gen.valid_count or 0,
            "Duplicates": gen.duplicate_count or 0,
            "Issues": gen.issue_count or 0,
        }

        meta = [
            ["Name", gen.name or "—"],
            ["Status", gen.status],
            ["Dataset type", gen.dataset_type],
            ["Domain", gen.domain],
            ["Saved dataset", str(gen.dataset_id) if gen.dataset_id else "not saved"],
            ["Created", _iso(gen.created_at) or "—"],
        ]

        sections: list[dict[str, Any]] = [
            {
                "heading": "Generation summary",
                "kind": "metrics",
                "items": [{"label": k, "value": str(v)} for k, v in summary.items()],
            }
        ]

        if issues:
            sections.append(
                {
                    "heading": f"Validation issues ({len(issues)})",
                    "kind": "table",
                    "columns": ["Severity", "Message", "Row"],
                    "rows": [
                        [
                            i.get("severity", ""),
                            _truncate(i.get("message"), 100),
                            i.get("temp_id") or "—",
                        ]
                        for i in issues[:TOP_N]
                    ],
                }
            )

        if rows:
            sections.append(
                {
                    "heading": f"Preview rows ({len(rows)})",
                    "kind": "table",
                    "columns": ["Input", "Expected output", "Status"],
                    "rows": [
                        [
                            _truncate(r.get("input"), 70),
                            _truncate(r.get("expected_output"), 70),
                            r.get("validation_status", ""),
                        ]
                        for r in rows[:TOP_N]
                    ],
                }
            )

        csv = {
            "columns": [
                "temp_id",
                "input",
                "context",
                "expected_output",
                "validation_status",
                "difficulty",
                "tags",
            ],
            "rows": [
                {
                    "temp_id": r.get("temp_id", ""),
                    "input": r.get("input", ""),
                    "context": r.get("context") or "",
                    "expected_output": r.get("expected_output") or "",
                    "validation_status": r.get("validation_status", ""),
                    "difficulty": (r.get("metadata") or {}).get("difficulty", ""),
                    "tags": ", ".join((r.get("metadata") or {}).get("tags", []) or []),
                }
                for r in rows
            ],
        }

        return {
            "report_type": "synthetic_generation",
            "title": f"Synthetic Dataset Report — {gen.name or gen.id}",
            "description": None,
            "generated_at": datetime.now(UTC).isoformat(),
            "summary": summary,
            "meta": meta,
            "sections": sections,
            "csv": csv,
        }

    # ------------------------------------------------------------------ #
    # CI gate
    # ------------------------------------------------------------------ #
    async def collect_ci_gate_report(
        self,
        org_id: uuid.UUID,
        gate_id: uuid.UUID,
        run_id: uuid.UUID | None = None,
    ) -> dict[str, Any]:
        service = CIGateService(self.db)
        gate = await service.get_gate(org_id, gate_id)  # raises NotFoundError

        meta = [
            ["Gate name", gate.name],
            ["Description", gate.description or "—"],
            ["Fail on regression", str(gate.fail_on_regression)],
            ["Baseline", str(gate.baseline_id) if gate.baseline_id else "—"],
        ]
        sections: list[dict[str, Any]] = []
        warnings: list[str] = []
        check = None

        if run_id is not None:
            try:
                check = await service.check_gate(org_id, gate_id, run_id)
            except CIGateError as exc:
                warnings.append(str(exc))

        if check is not None:
            summary = {
                "Gate": gate.name,
                "Status": check.status,
                "Passed": "yes" if check.passed else "no",
                "Violations": len(check.violations),
                "Regressions": sum(1 for r in check.regression_results if r.regressed),
            }
            sections.append(
                {
                    "heading": "Result",
                    "kind": "keyvalue",
                    "items": [
                        ["Status", check.status],
                        ["Passed", "yes" if check.passed else "no"],
                        ["Summary", check.summary],
                        ["Run", str(check.run_id)],
                    ],
                }
            )
            if check.violations:
                sections.append(
                    {
                        "heading": "Violations",
                        "kind": "table",
                        "columns": [
                            "Severity",
                            "Metric",
                            "Actual",
                            "Threshold",
                            "Message",
                        ],
                        "rows": [
                            [
                                v.severity,
                                v.metric,
                                _num(v.actual_value),
                                _num(v.threshold_value),
                                _truncate(v.message, 80),
                            ]
                            for v in check.violations
                        ],
                    }
                )
            regressed = [r for r in check.regression_results if r.regressed]
            if regressed:
                sections.append(
                    {
                        "heading": "Regressions vs baseline",
                        "kind": "table",
                        "columns": ["Metric", "Baseline", "Run", "Note"],
                        "rows": [
                            [
                                r.metric,
                                _num(r.baseline_value),
                                _num(r.run_value),
                                _truncate(r.message, 80),
                            ]
                            for r in regressed
                        ],
                    }
                )
            csv_rows = [
                {
                    "severity": v.severity,
                    "metric": v.metric,
                    "actual_value": _num(v.actual_value),
                    "threshold_value": _num(v.threshold_value),
                    "comparison": v.comparison,
                    "message": v.message,
                }
                for v in check.violations
            ]
            recommended = (
                "Gate passed — safe to merge."
                if check.passed
                else "Address the violations above before merging."
            )
        else:
            summary = {"Gate": gate.name, "Status": "not checked"}
            recommended = "Provide a completed eval run to check this gate."
            csv_rows = []

        # Thresholds section.
        if gate.thresholds:
            sections.append(
                {
                    "heading": "Thresholds",
                    "kind": "keyvalue",
                    "items": [[k, str(v)] for k, v in gate.thresholds.items()],
                }
            )
        sections.append(
            {"heading": "Recommended action", "kind": "text", "text": recommended}
        )

        return {
            "report_type": "ci_gate",
            "title": f"CI Gate Report — {gate.name}",
            "description": None,
            "generated_at": datetime.now(UTC).isoformat(),
            "summary": summary,
            "meta": meta,
            "sections": sections,
            "warnings": warnings,
            "ci_gate_check": (check.model_dump(mode="json") if check else None),
            "csv": {
                "columns": [
                    "severity",
                    "metric",
                    "actual_value",
                    "threshold_value",
                    "comparison",
                    "message",
                ],
                "rows": csv_rows,
            },
        }

    # ------------------------------------------------------------------ #
    # Leaderboard
    # ------------------------------------------------------------------ #
    async def collect_leaderboard_report(self, org_id: uuid.UUID) -> dict[str, Any]:
        analytics = AnalyticsService(self.db)
        overview = await analytics.get_dashboard_overview(org_id)
        leaderboard = await analytics.get_provider_leaderboard(org_id)

        summary = {
            "Total eval runs": overview.total_eval_runs,
            "Total red-team runs": overview.total_redteam_runs,
            "Avg pass rate": _pct(overview.avg_eval_pass_rate),
            "Avg hallucination rate": _pct(overview.avg_hallucination_rate),
            "Avg red-team risk": (
                "—"
                if overview.avg_redteam_risk_score is None
                else f"{overview.avg_redteam_risk_score:.0f}"
            ),
            "Providers ranked": leaderboard.total,
        }

        meta = [
            ["Providers", str(overview.total_providers)],
            ["Datasets", str(overview.total_datasets)],
            ["Flagged results", str(overview.total_flagged_results)],
            ["PII leakages", str(overview.total_pii_leakages)],
            ["Total cost (USD)", f"{overview.total_cost_usd:g}"],
        ]

        sections: list[dict[str, Any]] = [
            {
                "heading": "Overview",
                "kind": "metrics",
                "items": [{"label": k, "value": str(v)} for k, v in summary.items()],
            }
        ]

        if leaderboard.items:
            sections.append(
                {
                    "heading": "Provider leaderboard",
                    "kind": "table",
                    "columns": [
                        "Rank",
                        "Provider",
                        "Model",
                        "Composite",
                        "Pass rate",
                        "Risk",
                        "Eval runs",
                    ],
                    "rows": [
                        [
                            row.rank,
                            row.provider_name,
                            row.model,
                            _num(row.composite_score),
                            _pct(row.avg_pass_rate),
                            (
                                "—"
                                if row.avg_redteam_risk_score is None
                                else f"{row.avg_redteam_risk_score:.0f}"
                            ),
                            row.eval_run_count,
                        ]
                        for row in leaderboard.items
                    ],
                }
            )

        sections.append(
            {
                "heading": "Composite score formula",
                "kind": "text",
                "text": (
                    "Composite = 0.65 × eval quality + 0.20 × red-team safety "
                    "(1 − risk/100) + 0.15 × operations (latency + cost, "
                    "min-max normalized). Missing components are skipped and the "
                    "remaining weights renormalized."
                ),
            }
        )

        if overview.risk_summary is not None:
            rs = overview.risk_summary
            sections.append(
                {
                    "heading": "Risk summary",
                    "kind": "keyvalue",
                    "items": [
                        ["Flagged results", str(rs.total_flagged_results)],
                        ["PII leakages", str(rs.total_pii_leakages)],
                        ["High-risk red-team runs", str(rs.high_risk_redteam_runs)],
                        [
                            "Top failed categories",
                            ", ".join(rs.top_failed_categories) or "—",
                        ],
                    ],
                }
            )

        csv = {
            "columns": [
                "rank",
                "provider_name",
                "provider",
                "model",
                "composite_score",
                "avg_pass_rate",
                "avg_redteam_risk_score",
                "eval_run_count",
                "redteam_run_count",
                "total_cost_usd",
            ],
            "rows": [
                {
                    "rank": row.rank,
                    "provider_name": row.provider_name,
                    "provider": row.provider,
                    "model": row.model,
                    "composite_score": _num(row.composite_score),
                    "avg_pass_rate": _num(row.avg_pass_rate),
                    "avg_redteam_risk_score": _num(row.avg_redteam_risk_score),
                    "eval_run_count": row.eval_run_count,
                    "redteam_run_count": row.redteam_run_count,
                    "total_cost_usd": _num(row.total_cost_usd),
                }
                for row in leaderboard.items
            ],
        }

        return {
            "report_type": "leaderboard",
            "title": "Leaderboard Report",
            "description": "Provider/model leaderboard and analytics summary.",
            "generated_at": datetime.now(UTC).isoformat(),
            "summary": summary,
            "meta": meta,
            "sections": sections,
            "csv": csv,
        }
