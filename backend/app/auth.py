"""Authentication foundation (Phase 12).

Two modes, selected by ``AUTH_MODE``:

- ``local`` (default): no tokens required — the API operates against a single
  default local org/user. This keeps local dev and the test suite frictionless.
- ``jwt``: expects ``Authorization: Bearer <token>``. If ``SUPABASE_JWT_SECRET``
  is set the HS256 signature is verified; otherwise the token is decoded
  unverified (a foundation for wiring a real IdP later). Claims yield the
  org/user that requests are scoped to.

The JWT helpers are dependency-free (stdlib ``hmac``/``base64``) so tests stay
fully offline and we don't pull in a JWT library for the foundation.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from dataclasses import dataclass

from fastapi import Request, status

from app.config import settings
from app.errors import EvalForgeError


class AuthError(EvalForgeError):
    status_code = status.HTTP_401_UNAUTHORIZED
    code = "unauthorized"


@dataclass
class Principal:
    """The authenticated identity resolved from a token (or local default)."""

    email: str
    sub: str | None = None
    org_slug: str | None = None
    org_name: str | None = None


# --------------------------------------------------------------------------- #
# Minimal HS256 JWT (encode/decode) — stdlib only.
# --------------------------------------------------------------------------- #
def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(segment: str) -> bytes:
    padding = "=" * (-len(segment) % 4)
    return base64.urlsafe_b64decode(segment + padding)


def encode_jwt(claims: dict, secret: str, algorithm: str = "HS256") -> str:
    """Sign a JWT (HS256). Used in tests and for local token minting."""
    header = {"alg": algorithm, "typ": "JWT"}
    segments = [
        _b64url_encode(json.dumps(header, separators=(",", ":")).encode()),
        _b64url_encode(json.dumps(claims, separators=(",", ":")).encode()),
    ]
    signing_input = ".".join(segments).encode("ascii")
    signature = hmac.new(secret.encode(), signing_input, hashlib.sha256).digest()
    segments.append(_b64url_encode(signature))
    return ".".join(segments)


def decode_jwt(token: str) -> dict:
    """Decode (and, when a secret is configured, verify) a JWT.

    Raises :class:`AuthError` on a malformed/expired/invalid-signature token.
    """
    parts = token.split(".")
    if len(parts) != 3:
        raise AuthError("Malformed bearer token.")
    header_b64, payload_b64, signature_b64 = parts

    try:
        claims = json.loads(_b64url_decode(payload_b64))
    except (ValueError, json.JSONDecodeError) as exc:
        raise AuthError("Could not decode token payload.") from exc

    secret = settings.SUPABASE_JWT_SECRET
    if secret:
        signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
        expected = hmac.new(secret.encode(), signing_input, hashlib.sha256).digest()
        try:
            provided = _b64url_decode(signature_b64)
        except ValueError as exc:
            raise AuthError("Invalid token signature.") from exc
        if not hmac.compare_digest(expected, provided):
            raise AuthError("Invalid token signature.")

    exp = claims.get("exp")
    if exp is not None and isinstance(exp, int | float) and time.time() > exp:
        raise AuthError("Token has expired.")
    return claims


def principal_from_claims(claims: dict) -> Principal:
    """Map JWT claims onto a :class:`Principal`.

    Supports a top-level ``org_slug`` (or Supabase-style ``app_metadata.org_slug``)
    and falls back to a per-subject org so unmapped users still get isolation.
    """
    email = (
        claims.get("email")
        or claims.get("user_metadata", {}).get("email")
        or settings.DEFAULT_USER_EMAIL
    )
    sub = claims.get("sub")
    app_meta = claims.get("app_metadata") or {}
    org_slug = claims.get("org_slug") or app_meta.get("org_slug")
    if not org_slug:
        org_slug = f"org-{sub}" if sub else settings.DEFAULT_ORG_SLUG
    org_name = claims.get("org_name") or app_meta.get("org_name") or org_slug
    return Principal(email=email, sub=sub, org_slug=org_slug, org_name=org_name)


def get_bearer_token(request: Request) -> str | None:
    """Extract the bearer token from the Authorization header, if present."""
    header = request.headers.get("Authorization") or request.headers.get("authorization")
    if not header:
        return None
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        return None
    return token.strip()


def resolve_principal(request: Request) -> Principal | None:
    """Resolve the request's principal, or ``None`` to use the local default.

    In ``jwt`` mode a present token is always validated. A missing token is an
    error only when ``REQUIRE_AUTH`` is set; otherwise we fall back to local.
    """
    if settings.AUTH_MODE != "jwt":
        return None
    token = get_bearer_token(request)
    if token is None:
        if settings.REQUIRE_AUTH:
            raise AuthError("Authentication required: missing bearer token.")
        return None
    return principal_from_claims(decode_jwt(token))
