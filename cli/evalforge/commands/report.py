"""`evalforge report` — generate/download reports and PR scorecards."""

from __future__ import annotations

import json
from pathlib import Path

import typer

from evalforge import output
from evalforge.client import CLIError, EvalForgeClient

app = typer.Typer(help="Generate and download EvalForge reports.", no_args_is_help=True)

REPORT_TYPES = (
    "eval_run",
    "redteam_run",
    "synthetic_generation",
    "ci_gate",
    "leaderboard",
)
VALID_FORMATS = ("html", "json", "csv", "pdf", "markdown")


def _fmt(v) -> str:
    if v is None:
        return "—"
    if isinstance(v, float):
        return f"{v:g}"
    return str(v)


def build_pr_comment(result: dict) -> str:
    """Build a Markdown PR scorecard from a CIGateCheckResponse dict."""
    passed = result.get("passed")
    status = result.get("status", "unknown")
    icon = "✅" if passed else "❌"
    name = result.get("gate_name") or result.get("gate_id", "gate")

    lines = [
        f"## {icon} EvalForge Gate: {name}",
        "",
        f"**Status:** `{status}`  ",
        f"**Run:** `{result.get('run_id', '')}`  ",
        "",
        result.get("summary", ""),
        "",
    ]

    violations = result.get("violations", [])
    if violations:
        lines += [
            "### Violations",
            "",
            "| Severity | Metric | Actual | Threshold | Message |",
            "|---|---|---|---|---|",
        ]
        for v in violations:
            lines.append(
                f"| {v.get('severity', '')} | {v.get('metric', '')} | "
                f"{_fmt(v.get('actual_value'))} | {_fmt(v.get('threshold_value'))} | "
                f"{v.get('message', '')} |"
            )
        lines.append("")

    regressions = [r for r in result.get("regression_results", []) if r.get("regressed")]
    if regressions:
        lines += [
            "### Regressions vs baseline",
            "",
            "| Metric | Baseline | Run | Note |",
            "|---|---|---|---|",
        ]
        for r in regressions:
            lines.append(
                f"| {r.get('metric', '')} | {_fmt(r.get('baseline_value'))} | "
                f"{_fmt(r.get('run_value'))} | {r.get('message', '')} |"
            )
        lines.append("")

    lines.append("_Posted by the EvalForge CLI._")
    return "\n".join(lines)


@app.command("pr-comment")
def pr_comment(
    gate_result: str = typer.Option(
        ..., "--gate-result", help="Path to gate-result.json."
    ),
    output_file: str = typer.Option("pr-comment.md", "--output", "-o"),
) -> None:
    """Render a Markdown PR scorecard from a gate-result JSON file."""
    path = Path(gate_result)
    if not path.exists():
        output.error(f"File not found: {gate_result}")
        raise typer.Exit(2)
    try:
        result = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        output.error(f"Invalid JSON in {gate_result}: {exc}")
        raise typer.Exit(2)
    markdown = build_pr_comment(result)
    Path(output_file).write_text(markdown, encoding="utf-8")
    output.success(f"Wrote {output_file}")


@app.command("generate")
def generate(
    report_type: str = typer.Option(
        ..., "--type", help=f"Report type: {', '.join(REPORT_TYPES)}."
    ),
    source_id: str = typer.Option(
        None, "--source-id", help="Source item id (omit for leaderboard)."
    ),
    run_id: str = typer.Option(
        None, "--run-id", help="Completed eval run id (ci_gate reports)."
    ),
    formats: str = typer.Option("html,json", "--formats", help="Comma-separated."),
    title: str = typer.Option(None, "--title", help="Report title."),
    shareable: bool = typer.Option(False, "--shareable", help="Enable sharing."),
    include_raw: bool = typer.Option(False, "--include-raw", help="Include all rows."),
    failures_only: bool = typer.Option(
        False, "--failures-only", help="Eval reports: only flagged rows."
    ),
) -> None:
    """Generate a report artifact. Prints the report id and available formats."""
    if report_type not in REPORT_TYPES:
        output.error(f"Unknown --type '{report_type}'. Choose from: {REPORT_TYPES}.")
        raise typer.Exit(2)
    fmt_list = [f.strip() for f in formats.split(",") if f.strip()]
    bad = [f for f in fmt_list if f not in VALID_FORMATS]
    if bad:
        output.error(f"Unknown format(s): {', '.join(bad)}. Valid: {VALID_FORMATS}.")
        raise typer.Exit(2)

    payload: dict = {
        "report_type": report_type,
        "formats": fmt_list,
        "is_shareable": shareable,
        "include_raw_results": include_raw,
        "include_failures_only": failures_only,
    }
    if source_id:
        payload["source_id"] = source_id
    if run_id:
        payload["run_id"] = run_id
    if title:
        payload["title"] = title

    client = EvalForgeClient()
    try:
        data = client.post_json("/reports", json=payload)
    except CLIError as exc:
        output.error(exc.message)
        raise typer.Exit(exc.exit_code)

    artifact = data.get("artifact", {})
    available = sorted((artifact.get("formats") or {}).keys())
    output.success(f"Generated report {artifact.get('id')}")
    output.kv_table(
        artifact.get("title", "Report"),
        [
            ("id", str(artifact.get("id"))),
            ("type", str(artifact.get("report_type"))),
            ("formats", ", ".join(available) or "—"),
            ("shareable", "yes" if artifact.get("is_shareable") else "no"),
        ],
    )
    for fmt, err in (data.get("errors") or {}).items():
        output.warn(f"{fmt} skipped: {err}")
    raise typer.Exit(0)


@app.command("download")
def download(
    report_id: str = typer.Option(..., "--report-id", help="Report artifact id."),
    fmt: str = typer.Option("html", "--format", help="json|csv|html|pdf|markdown."),
    output_file: str = typer.Option(None, "--output", "-o", help="Output file path."),
) -> None:
    """Download a rendered report file to disk."""
    client = EvalForgeClient()
    try:
        resp = client.get(f"/reports/{report_id}/download?format={fmt}")
    except CLIError as exc:
        output.error(exc.message)
        raise typer.Exit(exc.exit_code)
    if resp.status_code >= 400:
        output.error(f"API error {resp.status_code}: could not download '{fmt}'.")
        raise typer.Exit(2)

    target = Path(output_file) if output_file else Path(f"report.{fmt}")
    target.write_bytes(resp.content)
    output.success(f"Wrote {target}")
    raise typer.Exit(0)


@app.command("cleanup-expired")
def cleanup_expired() -> None:
    """Delete expired report artifacts (rows + files) on the backend."""
    client = EvalForgeClient()
    try:
        data = client.post_json("/reports/cleanup-expired")
    except CLIError as exc:
        output.error(exc.message)
        raise typer.Exit(exc.exit_code)
    output.success(data.get("message", f"Deleted {data.get('deleted', 0)} report(s)."))
    raise typer.Exit(0)
