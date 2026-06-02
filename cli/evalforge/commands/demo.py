"""`evalforge demo` — helpers for the demo/interview flow."""

from __future__ import annotations

import typer

from evalforge import output
from evalforge.client import CLIError, EvalForgeClient

app = typer.Typer(help="Demo data helpers.", no_args_is_help=True)


@app.command("seed")
def seed() -> None:
    """Print the (safe) command to seed demo data on the backend.

    Seeding writes to the database, so it runs on the backend host rather than
    over the API. This command just shows you how.
    """
    output.console.print("Seed demo data by running this on the backend host:")
    output.console.print("  [bold]python -m app.scripts.seed_demo[/bold]")
    output.console.print("  python -m app.scripts.seed_demo --reset   # clear first")
    raise typer.Exit(0)


@app.command("readiness")
def readiness() -> None:
    """Show the backend's demo-readiness checklist."""
    client = EvalForgeClient()
    try:
        data = client.get_json("/system/demo-readiness")
    except CLIError as exc:
        output.error(exc.message)
        raise typer.Exit(exc.exit_code)
    checks = data.get("checks", {})
    output.kv_table(
        f"Demo readiness: {'READY' if data.get('ready') else 'not ready'}",
        [(k, "yes" if v else "no") for k, v in checks.items()],
    )
    for warning in data.get("warnings", []):
        output.warn(warning)
    raise typer.Exit(0)
