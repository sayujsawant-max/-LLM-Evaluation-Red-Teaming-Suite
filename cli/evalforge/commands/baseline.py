"""`evalforge baseline` — manage and compare regression baselines."""

from __future__ import annotations

import typer
from rich.table import Table

from evalforge import output
from evalforge.client import CLIError, EvalForgeClient

app = typer.Typer(help="Manage regression baselines.", no_args_is_help=True)


@app.command("list")
def list_baselines() -> None:
    """List baselines."""
    client = EvalForgeClient()
    try:
        data = client.get_json("/baselines")
    except CLIError as exc:
        output.error(exc.message)
        raise typer.Exit(exc.exit_code)
    items = data.get("items", [])
    if not items:
        output.warn("No baselines yet.")
        return
    table = Table(title="Baselines", title_justify="left")
    table.add_column("id")
    table.add_column("name")
    table.add_column("run id")
    table.add_column("created")
    for b in items:
        table.add_row(
            str(b["id"]),
            str(b.get("name") or "—"),
            str(b.get("run_id") or "—"),
            str(b.get("created_at") or "—"),
        )
    output.console.print(table)


@app.command("create")
def create(
    run_id: str = typer.Option(..., "--run-id", help="Completed eval run id."),
    name: str = typer.Option(..., "--name", help="Baseline name."),
    description: str = typer.Option(None, "--description"),
) -> None:
    """Pin a completed eval run as a baseline."""
    client = EvalForgeClient()
    try:
        b = client.post_json(
            "/baselines",
            json={"run_id": run_id, "name": name, "description": description},
        )
    except CLIError as exc:
        output.error(exc.message)
        raise typer.Exit(exc.exit_code)
    output.success(f"Created baseline {b['id']} ('{b['name']}').")


@app.command("compare")
def compare(
    baseline_id: str = typer.Option(..., "--baseline-id"),
    run_id: str = typer.Option(..., "--run-id"),
) -> None:
    """Compare an eval run against a baseline."""
    client = EvalForgeClient()
    try:
        data = client.get_json(f"/baselines/{baseline_id}/compare/{run_id}")
    except CLIError as exc:
        output.error(exc.message)
        raise typer.Exit(exc.exit_code)
    table = Table(
        title=f"Run vs baseline '{data['baseline_name']}'", title_justify="left"
    )
    table.add_column("metric")
    table.add_column("baseline")
    table.add_column("run")
    table.add_column("Δ")
    table.add_column("verdict")
    for d in data.get("metric_deltas", []):
        verdict = "[red]regressed[/red]" if d.get("regressed") else d.get("better", "")
        table.add_row(
            d["metric"],
            _fmt(d.get("baseline_value")),
            _fmt(d.get("run_value")),
            _fmt(d.get("delta")),
            verdict,
        )
    output.console.print(table)
    regressed = data.get("regressed_metrics", [])
    if regressed:
        output.warn(f"Regressed metrics: {', '.join(regressed)}")
    else:
        output.success("No regressions vs baseline.")


def _fmt(v) -> str:
    if v is None:
        return "—"
    if isinstance(v, float):
        return f"{v:g}"
    return str(v)
