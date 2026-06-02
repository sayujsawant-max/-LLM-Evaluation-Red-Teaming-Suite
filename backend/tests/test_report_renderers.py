"""Tests for the report renderers (pure functions, offline)."""

from __future__ import annotations

import csv
import io
import json
import uuid
from datetime import UTC, datetime
from decimal import Decimal

import pytest

from app.services.report_renderers import (
    csv_renderer,
    html_renderer,
    json_renderer,
    markdown_renderer,
    pdf_renderer,
)
from app.services.report_renderers.base import ReportRenderUnavailable


def _report_data() -> dict:
    return {
        "report_type": "eval_run",
        "title": "Eval Run Report",
        "description": None,
        "generated_at": datetime(2026, 6, 2, tzinfo=UTC).isoformat(),
        "summary": {"Pass rate": "67%", "Cost": Decimal("0.012")},
        "meta": [["Run id", uuid.uuid4()], ["Created", datetime.now(UTC)]],
        "sections": [
            {
                "heading": "Top failures",
                "kind": "table",
                "columns": ["Row", "Input", "Issue"],
                "rows": [[1, "<script>alert(1)</script>", "failed: relevance"]],
            },
            {"heading": "Notes", "kind": "text", "text": "All good & done."},
        ],
        "csv": {
            "columns": ["row_index", "input", "flagged", "scores"],
            "rows": [
                {"row_index": 0, "input": "hi", "flagged": False, "scores": {"a": 1}},
                {"row_index": 1, "input": "yo", "flagged": True, "scores": {"a": 0}},
            ],
        },
    }


def test_json_renderer_serializes_datetime_uuid_decimal() -> None:
    data = {
        "id": uuid.uuid4(),
        "when": datetime(2026, 1, 1, tzinfo=UTC),
        "cost": Decimal("1.5"),
        "nested": {"d": Decimal("0.25")},
    }
    out = json_renderer.render(data)
    parsed = json.loads(out)
    assert parsed["cost"] == 1.5
    assert parsed["nested"]["d"] == 0.25
    assert parsed["when"].startswith("2026-01-01")
    uuid.UUID(parsed["id"])  # round-trips as a string


def test_csv_renderer_outputs_valid_csv() -> None:
    out = csv_renderer.render(_report_data()).decode("utf-8")
    reader = list(csv.reader(io.StringIO(out)))
    assert reader[0] == ["row_index", "input", "flagged", "scores"]
    assert len(reader) == 3  # header + 2 rows
    assert reader[1][2] == "false"  # bool serialized
    assert json.loads(reader[1][3]) == {"a": 1}  # dict cell is JSON


def test_csv_renderer_empty_but_valid() -> None:
    out = csv_renderer.render({"csv": {"columns": ["a", "b"], "rows": []}}).decode(
        "utf-8"
    )
    reader = list(csv.reader(io.StringIO(out)))
    assert reader == [["a", "b"]]


def test_html_renderer_escapes_unsafe_content() -> None:
    out = html_renderer.render(_report_data()).decode("utf-8")
    assert out.startswith("<!doctype html>")
    assert "<script>alert(1)</script>" not in out
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in out
    assert "All good &amp; done." in out
    # Standalone: no external assets or scripts.
    assert "<script" not in out.replace("&lt;script&gt;", "")
    assert "http://" not in out and "https://" not in out


def test_markdown_gate_scorecard_renders_pass_fail_and_violations() -> None:
    data = {
        "report_type": "ci_gate",
        "title": "CI Gate Report",
        "ci_gate_check": {
            "gate_name": "Quality gate",
            "passed": False,
            "status": "failed",
            "run_id": "run-123",
            "summary": "Gate failed: 1 violation.",
            "violations": [
                {
                    "severity": "high",
                    "metric": "pass_rate",
                    "actual_value": 0.7,
                    "threshold_value": 0.9,
                    "message": "pass_rate 0.7 fails ≥ 0.9.",
                }
            ],
            "regression_results": [],
        },
    }
    out = markdown_renderer.render(data).decode("utf-8")
    assert "❌" in out
    assert "Quality gate" in out
    assert "### Violations" in out
    assert "pass_rate" in out


def test_markdown_generic_summary() -> None:
    out = markdown_renderer.render(_report_data()).decode("utf-8")
    assert "# Eval Run Report" in out
    assert "## Summary" in out


def test_pdf_renderer_real_returns_pdf_bytes() -> None:
    # reportlab is a declared dependency; the rendered bytes are a real PDF.
    out = pdf_renderer.render(_report_data())
    assert out[:5] == b"%PDF-"


def test_pdf_renderer_unavailable_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    def _boom():
        raise ReportRenderUnavailable("PDF engine missing.")

    monkeypatch.setattr(pdf_renderer, "_require_reportlab", _boom)
    with pytest.raises(ReportRenderUnavailable):
        pdf_renderer.render(_report_data())
