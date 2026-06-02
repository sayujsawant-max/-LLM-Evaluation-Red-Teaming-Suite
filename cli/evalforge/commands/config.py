"""`evalforge config` — manage local CLI configuration."""

from __future__ import annotations

import typer

from evalforge import config, output

app = typer.Typer(
    help="Configure the CLI (API URL + optional API key).", no_args_is_help=True
)


@app.command("set")
def set_config(
    api_url: str = typer.Option(None, "--api-url", help="Backend base URL."),
    api_key: str = typer.Option(None, "--api-key", help="Optional API key."),
) -> None:
    """Set the API URL and/or API key."""
    if api_url is None and api_key is None:
        output.error("Nothing to set. Pass --api-url and/or --api-key.")
        raise typer.Exit(2)
    config.set_values(api_url=api_url, api_key=api_key)
    output.success(f"Saved config to {config.config_path()}")


@app.command("show")
def show() -> None:
    """Show the current configuration (API key is masked)."""
    output.kv_table(
        "EvalForge CLI config",
        [
            ("config file", str(config.config_path())),
            ("api_url", config.get_api_url()),
            ("api_key", config.mask_key(config.get_api_key())),
        ],
    )
