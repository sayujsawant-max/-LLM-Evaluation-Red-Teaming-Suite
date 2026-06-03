"""SSRF guard for user-supplied provider endpoint URLs.

Custom/Ollama providers let a user store an ``endpoint_url`` that EvalForge
passes to litellm as ``api_base``. Without a guard, that is a server-side
request forgery surface: a request could be aimed at cloud metadata endpoints
(``169.254.169.254``) or internal services. :func:`validate_provider_endpoint`
enforces an http(s) scheme and, in production, blocks hosts that resolve to
private/loopback/link-local/reserved addresses. An explicit allowlist (most
restrictive) takes precedence when configured.
"""

from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlparse

from app.config import settings


class EndpointNotAllowed(ValueError):
    """Raised when a provider endpoint URL is rejected by the SSRF guard."""


def _resolved_ips(host: str) -> list[ipaddress.IPv4Address | ipaddress.IPv6Address]:
    """Resolve ``host`` to IP addresses (catches DNS pointing at internal ranges)."""
    ips: list[ipaddress.IPv4Address | ipaddress.IPv6Address] = []
    for info in socket.getaddrinfo(host, None):
        addr = info[4][0]
        try:
            ips.append(ipaddress.ip_address(addr.split("%")[0]))
        except ValueError:
            continue
    return ips


def _is_blocked_ip(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_reserved
        or ip.is_multicast
        or ip.is_unspecified
    )


def validate_provider_endpoint(endpoint_url: str | None) -> None:
    """Validate a provider endpoint URL, raising :class:`EndpointNotAllowed`.

    A falsy URL is a no-op (managed providers don't supply one). The check is:

    1. scheme must be http/https and a host must be present;
    2. if ``PROVIDER_ENDPOINT_ALLOWLIST`` is set, the host must be in it;
    3. otherwise, unless ``PROVIDER_ENDPOINT_ALLOW_PRIVATE`` is true, the host
       must not resolve to a private/loopback/link-local/reserved address.
    """
    if not endpoint_url:
        return

    parsed = urlparse(endpoint_url)
    if parsed.scheme not in ("http", "https"):
        raise EndpointNotAllowed("Provider endpoint must use http or https.")
    host = parsed.hostname
    if not host:
        raise EndpointNotAllowed("Provider endpoint URL has no host.")

    allowlist = [h.lower() for h in settings.PROVIDER_ENDPOINT_ALLOWLIST if h]
    if allowlist:
        if host.lower() not in allowlist:
            raise EndpointNotAllowed(
                "Provider endpoint host is not in the configured allowlist."
            )
        return  # explicitly trusted host

    if settings.PROVIDER_ENDPOINT_ALLOW_PRIVATE:
        return  # dev mode: local Ollama / custom hosts permitted

    try:
        resolved = _resolved_ips(host)
    except socket.gaierror as exc:
        raise EndpointNotAllowed("Provider endpoint host could not be resolved.") from exc
    if not resolved:
        raise EndpointNotAllowed("Provider endpoint host could not be resolved.")
    for ip in resolved:
        if _is_blocked_ip(ip):
            raise EndpointNotAllowed(
                "Provider endpoint resolves to a private/internal address (blocked)."
            )
