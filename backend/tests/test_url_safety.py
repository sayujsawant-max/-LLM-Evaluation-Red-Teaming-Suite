"""Tests for the provider-endpoint SSRF guard."""

from __future__ import annotations

import pytest

from app.config import settings
from app.services.url_safety import EndpointNotAllowed, validate_provider_endpoint


@pytest.fixture
def block_private(monkeypatch: pytest.MonkeyPatch) -> None:
    """Production-style: block private endpoints, no allowlist."""
    monkeypatch.setattr(settings, "PROVIDER_ENDPOINT_ALLOW_PRIVATE", False)
    monkeypatch.setattr(settings, "PROVIDER_ENDPOINT_ALLOWLIST", [])


def test_empty_url_is_noop() -> None:
    validate_provider_endpoint(None)
    validate_provider_endpoint("")


def test_non_http_scheme_rejected(block_private: None) -> None:
    for url in ("file:///etc/passwd", "gopher://x", "ftp://host/x"):
        with pytest.raises(EndpointNotAllowed):
            validate_provider_endpoint(url)


def test_loopback_and_metadata_blocked_in_prod(block_private: None) -> None:
    # Loopback, link-local cloud metadata, and private ranges all rejected.
    for url in (
        "http://127.0.0.1:11434",
        "http://localhost:8000",
        "http://169.254.169.254/latest/meta-data/",
        "http://10.0.0.5/v1",
        "http://192.168.1.10:1234",
    ):
        with pytest.raises(EndpointNotAllowed):
            validate_provider_endpoint(url)


def test_public_host_allowed_in_prod(block_private: None) -> None:
    # A public IP literal resolves to itself and is permitted.
    validate_provider_endpoint("https://8.8.8.8/v1")


def test_allow_private_permits_localhost(monkeypatch: pytest.MonkeyPatch) -> None:
    # Dev default: local Ollama must keep working.
    monkeypatch.setattr(settings, "PROVIDER_ENDPOINT_ALLOW_PRIVATE", True)
    monkeypatch.setattr(settings, "PROVIDER_ENDPOINT_ALLOWLIST", [])
    validate_provider_endpoint("http://127.0.0.1:11434")


def test_allowlist_is_most_restrictive(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "PROVIDER_ENDPOINT_ALLOW_PRIVATE", True)
    monkeypatch.setattr(settings, "PROVIDER_ENDPOINT_ALLOWLIST", ["api.openai.com"])
    # In the allowlist → ok, even though allow_private is true.
    validate_provider_endpoint("https://api.openai.com/v1")
    # Not in the allowlist → blocked despite allow_private.
    with pytest.raises(EndpointNotAllowed):
        validate_provider_endpoint("http://127.0.0.1:11434")
