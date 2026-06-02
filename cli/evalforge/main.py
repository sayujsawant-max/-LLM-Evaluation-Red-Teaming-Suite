"""EvalForge CLI entry point (Typer).

Wires the command groups (config, run, baseline, gate, report) to the backend.
The CLI never calls LLM providers directly — it talks only to the EvalForge API.
"""

from __future__ import annotations

import typer

from evalforge import __version__
from evalforge.client import CLIError, EvalForgeClient
from evalforge.commands import baseline as baseline_cmd
from evalforge.commands import config as config_cmd
from evalforge.commands import demo as demo_cmd
from evalforge.commands import gate as gate_cmd
from evalforge.commands import report as report_cmd
from evalforge.commands import run as run_cmd
from evalforge.output import console, error, kv_table

app = typer.Typer(
    name="evalforge",
    help="EvalForge AI — LLM evaluation & red-teaming from the command line.",
    no_args_is_help=True,
    add_completion=False,
)

app.add_typer(config_cmd.app, name="config")
app.add_typer(run_cmd.app, name="run")
app.add_typer(baseline_cmd.app, name="baseline")
app.add_typer(gate_cmd.app, name="gate")
app.add_typer(report_cmd.app, name="report")
app.add_typer(demo_cmd.app, name="demo")


@app.command()
def version() -> None:
    """Print the CLI version."""
    console.print(f"EvalForge CLI v{__version__}")


@app.command()
def doctor() -> None:
    """Check backend health (API, database, redis, storage, reportlab)."""
    client = EvalForgeClient()
    try:
        status = client.get_json("/system/status")
    except CLIError as exc:
        error(exc.message)
        raise typer.Exit(exc.exit_code)
    kv_table(
        f"EvalForge backend @ {client.base_url}",
        [
            ("version", str(status.get("version"))),
            ("environment", str(status.get("environment"))),
            ("auth mode", str(status.get("auth_mode"))),
            ("database", str(status.get("database"))),
            ("redis", str(status.get("redis"))),
            ("storage", str(status.get("storage"))),
            ("reportlab", str(status.get("reportlab_available"))),
            ("celery configured", str(status.get("celery_configured"))),
        ],
    )
    raise typer.Exit(0)


if __name__ == "__main__":
    app()
