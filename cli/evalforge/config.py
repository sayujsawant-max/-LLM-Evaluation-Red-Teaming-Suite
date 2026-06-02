"""Local CLI configuration (API URL + optional API key).

Stored as JSON at ``$EVALFORGE_CONFIG_DIR/config.json`` (defaults to
``~/.evalforge/config.json``). The API key is never printed in full.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

DEFAULT_API_URL = "http://localhost:8000"


def config_dir() -> Path:
    override = os.environ.get("EVALFORGE_CONFIG_DIR")
    return Path(override) if override else Path.home() / ".evalforge"


def config_path() -> Path:
    return config_dir() / "config.json"


def load_config() -> dict[str, Any]:
    path = config_path()
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}


def save_config(data: dict[str, Any]) -> None:
    d = config_dir()
    d.mkdir(parents=True, exist_ok=True)
    config_path().write_text(json.dumps(data, indent=2), encoding="utf-8")


def set_values(**values: Any) -> dict[str, Any]:
    cfg = load_config()
    for key, value in values.items():
        if value is not None:
            cfg[key] = value
    save_config(cfg)
    return cfg


def get_api_url() -> str:
    # Env var wins (handy in CI), then config file, then default.
    return os.environ.get("EVALFORGE_API_URL") or load_config().get(
        "api_url", DEFAULT_API_URL
    )


def get_api_key() -> str | None:
    return os.environ.get("EVALFORGE_API_KEY") or load_config().get("api_key")


def mask_key(key: str | None) -> str:
    if not key:
        return "(not set)"
    if len(key) <= 8:
        return "****"
    return f"{key[:4]}…{key[-4:]}"
