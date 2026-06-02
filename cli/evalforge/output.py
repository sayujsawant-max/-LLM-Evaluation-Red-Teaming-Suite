"""Rich-based terminal output helpers for the CLI."""

from __future__ import annotations

import json
from typing import Any

from rich.console import Console
from rich.table import Table

console = Console()
err_console = Console(stderr=True)

_SEVERITY_STYLE = {
    "critical": "bold red",
    "high": "red",
    "medium": "yellow",
    "low": "dim",
}


def success(message: str) -> None:
    console.print(f"[bold green]✓[/bold green] {message}")


def failure(message: str) -> None:
    console.print(f"[bold red]✗[/bold red] {message}")


def warn(message: str) -> None:
    console.print(f"[yellow]![/yellow] {message}")


def error(message: str) -> None:
    err_console.print(f"[bold red]error:[/bold red] {message}")


def print_json(data: Any) -> None:
    console.print_json(json.dumps(data))


def kv_table(title: str, rows: list[tuple[str, str]]) -> None:
    table = Table(title=title, show_header=False, title_justify="left", box=None)
    table.add_column(style="dim")
    table.add_column()
    for key, value in rows:
        table.add_row(key, value)
    console.print(table)


def violations_table(violations: list[dict[str, Any]]) -> None:
    if not violations:
        return
    table = Table(title="Violations", title_justify="left")
    table.add_column("Severity")
    table.add_column("Metric")
    table.add_column("Actual")
    table.add_column("Threshold")
    table.add_column("Message")
    for v in violations:
        style = _SEVERITY_STYLE.get(v.get("severity", ""), "")
        table.add_row(
            (
                f"[{style}]{v.get('severity', '')}[/{style}]"
                if style
                else v.get("severity", "")
            ),
            str(v.get("metric", "")),
            _fmt(v.get("actual_value")),
            _fmt(v.get("threshold_value")),
            str(v.get("message", "")),
        )
    console.print(table)


def _fmt(v: Any) -> str:
    if v is None:
        return "—"
    if isinstance(v, float):
        return f"{v:g}"
    return str(v)
