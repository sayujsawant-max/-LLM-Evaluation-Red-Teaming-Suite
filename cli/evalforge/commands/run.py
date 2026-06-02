"""`evalforge run` — inspect, wait on, and export eval runs."""

from __future__ import annotations

import json
import time
from pathlib import Path

import typer

from evalforge import output
from evalforge.client import CLIError, EvalForgeClient

app = typer.Typer(help="Inspect evaluation runs.", no_args_is_help=True)

TERMINAL = {"completed", "failed", "cancelled"}


def _pct(v) -> str:
    return "—" if v is None else f"{round(v * 100)}%"


@app.command("status")
def status(run_id: str = typer.Argument(..., help="Eval run id.")) -> None:
    """Print a run's status, progress, and headline metrics."""
    client = EvalForgeClient()
    try:
        run = client.get_json(f"/eval-runs/{run_id}")
    except CLIError as exc:
        output.error(exc.message)
        raise typer.Exit(exc.exit_code)
    agg = run.get("aggregate_scores") or {}
    output.kv_table(
        f"Eval run {run_id}",
        [
            ("name", str(run.get("name") or "—")),
            ("status", str(run.get("status"))),
            (
                "progress",
                f"{run.get('completed_rows', 0)}/{run.get('total_rows') or '?'}"
                f" ({run.get('failed_rows', 0)} failed)",
            ),
            ("pass rate", _pct(agg.get("pass_rate"))),
            ("hallucination rate", _pct(agg.get("hallucination_rate"))),
            ("avg latency", f"{run.get('avg_latency_ms') or '—'} ms"),
            ("cost", f"${run.get('cost_usd') or 0}"),
        ],
    )


@app.command("wait")
def wait(
    run_id: str = typer.Argument(..., help="Eval run id."),
    timeout: int = typer.Option(900, "--timeout", help="Max seconds to wait."),
    poll_interval: int = typer.Option(
        15, "--poll-interval", help="Seconds between polls."
    ),
) -> None:
    """Poll until the run finishes.

    Exit codes: 0 completed, 1 failed/cancelled, 2 timeout/error.
    """
    client = EvalForgeClient()
    deadline = time.monotonic() + timeout
    while True:
        try:
            run = client.get_json(f"/eval-runs/{run_id}")
        except CLIError as exc:
            output.error(exc.message)
            raise typer.Exit(2)
        state = run.get("status")
        if state in TERMINAL:
            if state == "completed":
                output.success(f"Run {run_id} completed.")
                raise typer.Exit(0)
            output.failure(f"Run {run_id} ended as '{state}'.")
            raise typer.Exit(1)
        if time.monotonic() >= deadline:
            output.error(f"Timed out after {timeout}s (run still '{state}').")
            raise typer.Exit(2)
        output.console.print(f"[dim]run is '{state}', waiting {poll_interval}s…[/dim]")
        time.sleep(poll_interval)


@app.command("export")
def export(
    run_id: str = typer.Argument(..., help="Eval run id."),
    output_file: str = typer.Option("eval-results.json", "--output", "-o"),
) -> None:
    """Export a run + results to a JSON file."""
    client = EvalForgeClient()
    try:
        data = client.get_json(f"/eval-runs/{run_id}/export")
    except CLIError as exc:
        output.error(exc.message)
        raise typer.Exit(exc.exit_code)
    Path(output_file).write_text(json.dumps(data, indent=2), encoding="utf-8")
    output.success(f"Wrote {output_file}")
