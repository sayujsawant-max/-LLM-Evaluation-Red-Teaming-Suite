"""Thin HTTP client for the EvalForge backend used by the CLI.

Wraps ``httpx`` with the configured base URL + optional API key. Network errors
become a :class:`CLIError` with exit code 2 so commands can map them cleanly.
"""

from __future__ import annotations

from typing import Any

import httpx

from evalforge import config

API_PREFIX = "/api/v1"


class CLIError(Exception):
    """A user-facing CLI error carrying a process exit code."""

    def __init__(self, message: str, exit_code: int = 2) -> None:
        super().__init__(message)
        self.message = message
        self.exit_code = exit_code


class EvalForgeClient:
    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        timeout: float = 30.0,
    ) -> None:
        self.base_url = (base_url or config.get_api_url()).rstrip("/")
        self.api_key = api_key if api_key is not None else config.get_api_key()
        self.timeout = timeout

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}

    def request(self, method: str, path: str, json: Any | None = None) -> httpx.Response:
        url = f"{self.base_url}{API_PREFIX}{path}"
        try:
            return httpx.request(
                method,
                url,
                json=json,
                headers=self._headers(),
                timeout=self.timeout,
            )
        except httpx.HTTPError as exc:
            raise CLIError(f"Could not reach the API at {url}: {exc}", exit_code=2)

    def get(self, path: str) -> httpx.Response:
        return self.request("GET", path)

    def post(self, path: str, json: Any | None = None) -> httpx.Response:
        return self.request("POST", path, json=json)

    # -- helpers that raise CLIError on non-2xx -------------------------- #
    def get_json(self, path: str) -> Any:
        resp = self.get(path)
        return _json_or_error(resp)

    def post_json(self, path: str, json: Any | None = None) -> Any:
        resp = self.post(path, json=json)
        return _json_or_error(resp)


def _json_or_error(resp: httpx.Response) -> Any:
    if resp.status_code >= 400:
        raise CLIError(_error_message(resp), exit_code=2)
    return resp.json()


def _error_message(resp: httpx.Response) -> str:
    try:
        body = resp.json()
        msg = body.get("error", {}).get("message") or body
    except Exception:  # noqa: BLE001
        msg = resp.text
    return f"API error {resp.status_code}: {msg}"
