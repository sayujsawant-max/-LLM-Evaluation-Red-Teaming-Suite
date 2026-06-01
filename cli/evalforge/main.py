"""EvalForge CLI entry point (Typer).

Phase 1 ships a scaffold only: the command tree exists so the interface is
visible and documented, but subcommands print a "not implemented" notice
instead of calling the API. Phase 9 wires these to the backend.
"""

from __future__ import annotations

import typer
from rich.console import Console

from evalforge import __version__

app = typer.Typer(
    name="evalforge",
    help="EvalForge AI — LLM evaluation & red-teaming from the command line.",
    no_args_is_help=True,
    add_completion=False,
)
console = Console()

# Subcommand groups (placeholders for Phase 9).
run_app = typer.Typer(help="Launch and inspect evaluation runs.", no_args_is_help=True)
dataset_app = typer.Typer(help="Manage datasets.", no_args_is_help=True)
redteam_app = typer.Typer(help="Run red-team attacks.", no_args_is_help=True)
gate_app = typer.Typer(help="Check CI gates.", no_args_is_help=True)

app.add_typer(run_app, name="run")
app.add_typer(dataset_app, name="dataset")
app.add_typer(redteam_app, name="redteam")
app.add_typer(gate_app, name="gate")


def _not_implemented(command: str) -> None:
    console.print(
        f"[yellow]`evalforge {command}` is not implemented yet "
        f"(arrives in Phase 9).[/yellow]"
    )


@app.command()
def version() -> None:
    """Print the CLI version."""
    console.print(f"EvalForge CLI v{__version__}")


@run_app.command("start")
def run_start() -> None:
    """Start a new eval run (placeholder)."""
    _not_implemented("run start")


@gate_app.command("check")
def gate_check() -> None:
    """Check a CI gate; exits non-zero on failure (placeholder)."""
    _not_implemented("gate check")


if __name__ == "__main__":
    app()
