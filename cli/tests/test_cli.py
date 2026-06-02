"""CLI tests — HTTP is mocked, no real API/LLM calls."""

from __future__ import annotations

import httpx
import pytest
from typer.testing import CliRunner

from evalforge.commands.report import build_pr_comment
from evalforge.main import app

runner = CliRunner()


@pytest.fixture(autouse=True)
def _isolate_config(tmp_path, monkeypatch):
    """Point config at a temp dir and clear env overrides."""
    monkeypatch.setenv("EVALFORGE_CONFIG_DIR", str(tmp_path))
    monkeypatch.delenv("EVALFORGE_API_KEY", raising=False)
    monkeypatch.delenv("EVALFORGE_API_URL", raising=False)


def _mock_request(monkeypatch, *, status=200, json_body=None, raise_error=False):
    def fake(method, url, json=None, headers=None, timeout=None):  # noqa: A002
        if raise_error:
            raise httpx.ConnectError("connection refused")
        return httpx.Response(status, json=json_body if json_body is not None else {})

    monkeypatch.setattr("evalforge.client.httpx.request", fake)


# --------------------------------------------------------------------------- #
# Config
# --------------------------------------------------------------------------- #
def test_config_set_and_show_masks_key():
    set_result = runner.invoke(
        app, ["config", "set", "--api-key", "sk-secret-123456", "--api-url", "http://x"]
    )
    assert set_result.exit_code == 0

    show = runner.invoke(app, ["config", "show"])
    assert show.exit_code == 0
    assert "sk-secret-123456" not in show.output  # never print the full key
    assert "sk-s" in show.output  # masked prefix


# --------------------------------------------------------------------------- #
# Gate check exit codes
# --------------------------------------------------------------------------- #
def test_gate_check_exits_0_on_pass(monkeypatch):
    _mock_request(
        monkeypatch,
        status=200,
        json_body={"passed": True, "status": "passed", "summary": "ok", "violations": []},
    )
    result = runner.invoke(app, ["gate", "check", "--gate-id", "g", "--run-id", "r"])
    assert result.exit_code == 0


def test_gate_check_exits_1_on_fail(monkeypatch):
    _mock_request(
        monkeypatch,
        status=200,
        json_body={
            "passed": False,
            "status": "failed",
            "summary": "bad",
            "violations": [
                {
                    "metric": "pass_rate",
                    "actual_value": 0.5,
                    "threshold_value": 0.8,
                    "severity": "high",
                    "message": "too low",
                }
            ],
        },
    )
    result = runner.invoke(app, ["gate", "check", "--gate-id", "g", "--run-id", "r"])
    assert result.exit_code == 1


def test_gate_check_exits_2_on_api_error(monkeypatch):
    _mock_request(monkeypatch, raise_error=True)
    result = runner.invoke(app, ["gate", "check", "--gate-id", "g", "--run-id", "r"])
    assert result.exit_code == 2


def test_gate_check_json_output(monkeypatch):
    _mock_request(
        monkeypatch,
        status=200,
        json_body={"passed": True, "status": "passed", "violations": []},
    )
    result = runner.invoke(
        app, ["gate", "check", "--gate-id", "g", "--run-id", "r", "--json"]
    )
    assert result.exit_code == 0
    assert '"passed": true' in result.output


# --------------------------------------------------------------------------- #
# Run wait
# --------------------------------------------------------------------------- #
def test_run_wait_completed(monkeypatch):
    _mock_request(monkeypatch, status=200, json_body={"status": "completed"})
    result = runner.invoke(app, ["run", "wait", "abc", "--timeout", "5"])
    assert result.exit_code == 0


def test_run_wait_timeout(monkeypatch):
    _mock_request(monkeypatch, status=200, json_body={"status": "running"})
    result = runner.invoke(app, ["run", "wait", "abc", "--timeout", "0"])
    assert result.exit_code == 2


def test_run_wait_failed(monkeypatch):
    _mock_request(monkeypatch, status=200, json_body={"status": "failed"})
    result = runner.invoke(app, ["run", "wait", "abc", "--timeout", "5"])
    assert result.exit_code == 1


# --------------------------------------------------------------------------- #
# PR comment generation
# --------------------------------------------------------------------------- #
def test_build_pr_comment_failed():
    md = build_pr_comment(
        {
            "gate_name": "Quality",
            "run_id": "run-1",
            "passed": False,
            "status": "failed",
            "summary": "Gate 'Quality' failed: 1 violation(s) (1 high).",
            "violations": [
                {
                    "severity": "high",
                    "metric": "pass_rate",
                    "actual_value": 0.5,
                    "threshold_value": 0.8,
                    "message": "too low",
                }
            ],
            "regression_results": [],
        }
    )
    assert "❌" in md
    assert "Quality" in md
    assert "| high | pass_rate |" in md


def test_build_pr_comment_passed():
    md = build_pr_comment(
        {
            "gate_name": "Q",
            "run_id": "r",
            "passed": True,
            "status": "passed",
            "summary": "ok",
        }
    )
    assert "✅" in md


# --------------------------------------------------------------------------- #
# report generate / download
# --------------------------------------------------------------------------- #
def test_report_generate_success(monkeypatch):
    _mock_request(
        monkeypatch,
        status=201,
        json_body={
            "artifact": {
                "id": "rep-123",
                "title": "Eval Run Report",
                "report_type": "eval_run",
                "formats": {"html": "r.html", "json": "r.json"},
                "is_shareable": False,
            },
            "errors": {},
            "message": "Report generated.",
        },
    )
    result = runner.invoke(
        app,
        [
            "report",
            "generate",
            "--type",
            "eval_run",
            "--source-id",
            "run-1",
            "--formats",
            "html,json",
        ],
    )
    assert result.exit_code == 0
    assert "rep-123" in result.output


def test_report_generate_unknown_type_exits_2(monkeypatch):
    _mock_request(monkeypatch, status=201, json_body={})
    result = runner.invoke(app, ["report", "generate", "--type", "bogus"])
    assert result.exit_code == 2


def test_report_cleanup_expired(monkeypatch):
    _mock_request(
        monkeypatch, status=200, json_body={"deleted": 2, "message": "Deleted 2."}
    )
    result = runner.invoke(app, ["report", "cleanup-expired"])
    assert result.exit_code == 0


# --------------------------------------------------------------------------- #
# doctor
# --------------------------------------------------------------------------- #
def test_doctor_success(monkeypatch):
    _mock_request(
        monkeypatch,
        status=200,
        json_body={
            "version": "0.1.0",
            "environment": "development",
            "auth_mode": "local",
            "database": "ok",
            "redis": "not_configured",
            "storage": "ok",
            "reportlab_available": True,
            "celery_configured": True,
        },
    )
    result = runner.invoke(app, ["doctor"])
    assert result.exit_code == 0
    assert "0.1.0" in result.output


def test_doctor_api_error_exits_2(monkeypatch):
    _mock_request(monkeypatch, raise_error=True)
    result = runner.invoke(app, ["doctor"])
    assert result.exit_code == 2


def test_report_download_writes_file(monkeypatch, tmp_path):
    _mock_request(monkeypatch, status=200, json_body={"ok": True})
    out = tmp_path / "report.html"
    result = runner.invoke(
        app,
        [
            "report",
            "download",
            "--report-id",
            "rep-123",
            "--format",
            "html",
            "--output",
            str(out),
        ],
    )
    assert result.exit_code == 0
    assert out.exists()
