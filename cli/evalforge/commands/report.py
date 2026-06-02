"""`evalforge report` — generate a PR-comment scorecard from a gate result."""

from __future__ import annotations

import json
from pathlib import Path

import typer

from evalforge import output

app = typer.Typer(help="Generate reports from gate results.", no_args_is_help=True)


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
