"""`evalforge gate` — list CI gates and check eval runs against them.

``gate check`` exit codes (for CI): 0 = gate passed, 1 = gate failed,
2 = request/error.
"""

from __future__ import annotations

import typer
from rich.table import Table

from evalforge import output
from evalforge.client import CLIError, EvalForgeClient

app = typer.Typer(help="Check CI gates.", no_args_is_help=True)


@app.command("list")
def list_gates() -> None:
    """List CI gates."""
    client = EvalForgeClient()
    try:
        data = client.get_json("/ci-gates")
    except CLIError as exc:
        output.error(exc.message)
        raise typer.Exit(exc.exit_code)
    items = data.get("items", [])
    if not items:
        output.warn("No CI gates yet.")
        return
    table = Table(title="CI gates", title_justify="left")
    table.add_column("id")
    table.add_column("name")
    table.add_column("active")
    table.add_column("thresholds")
    table.add_column("baseline")
    for g in items:
        table.add_row(
            str(g["id"]),
            str(g.get("name") or "—"),
            "yes" if g.get("is_active") else "no",
            str(len(g.get("thresholds") or {})),
            str(g.get("baseline_id") or "—"),
        )
    output.console.print(table)


@app.command("check")
def check(
    gate_id: str = typer.Option(..., "--gate-id"),
    run_id: str = typer.Option(..., "--run-id"),
    json_output: bool = typer.Option(False, "--json", help="Print raw JSON (for CI)."),
) -> None:
    """Check a run against a gate. Exits 0 passed, 1 failed, 2 error."""
    client = EvalForgeClient()
    try:
        data = client.post_json(f"/ci-gates/{gate_id}/check", json={"run_id": run_id})
    except CLIError as exc:
        if json_output:
            output.print_json({"status": "error", "passed": False, "error": exc.message})
        else:
            output.error(exc.message)
        raise typer.Exit(2)

    if json_output:
        output.print_json(data)
    else:
        _render(data)

    raise typer.Exit(0 if data.get("passed") else 1)


def _render(data: dict) -> None:
    passed = data.get("passed")
    status = data.get("status", "")
    if passed:
        output.success(data.get("summary") or f"Gate passed ({status}).")
    else:
        output.failure(data.get("summary") or "Gate failed.")
    output.violations_table(data.get("violations", []))

    regressions = [r for r in data.get("regression_results", []) if r.get("regressed")]
    if regressions:
        table = Table(title="Regressions vs baseline", title_justify="left")
        table.add_column("metric")
        table.add_column("baseline")
        table.add_column("run")
        table.add_column("message")
        for r in regressions:
            table.add_row(
                r["metric"],
                _fmt(r.get("baseline_value")),
                _fmt(r.get("run_value")),
                str(r.get("message", "")),
            )
        output.console.print(table)


def _fmt(v) -> str:
    if v is None:
        return "—"
    if isinstance(v, float):
        return f"{v:g}"
    return str(v)
