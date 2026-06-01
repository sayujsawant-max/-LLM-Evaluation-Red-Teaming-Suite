"""Symmetric encryption for provider API keys (AES-256-GCM).

Provider keys are encrypted at rest: the database only ever stores the
ciphertext produced by :func:`encrypt_secret`. The raw key is decrypted in
memory only when a provider connection is actually tested or used, and is never
logged or returned in an API response.

The encryption key comes from the ``ENCRYPTION_KEY`` environment variable and
must be a base64-encoded 32-byte (256-bit) value. Generate one with::

    python -c "import os,base64; print(base64.urlsafe_b64encode(os.urandom(32)).decode())"

(A ``cryptography`` Fernet key — ``Fernet.generate_key()`` — is also accepted,
since it is likewise 32 url-safe-base64 bytes.)

Ciphertext layout (then base64-encoded for storage)::

    [ 12-byte nonce ][ AES-GCM ciphertext + 16-byte tag ]
"""

from __future__ import annotations

import base64
import binascii
import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.config import settings

NONCE_SIZE = 12  # 96-bit nonce recommended for GCM
KEY_SIZE = 32  # AES-256


class EncryptionError(Exception):
    """Raised when encryption/decryption fails or the key is misconfigured."""


def _load_key() -> bytes:
    """Return the 32-byte AES key, raising a clear error if misconfigured."""
    raw = (settings.ENCRYPTION_KEY or "").strip()
    if not raw or raw == "change-me":
        raise EncryptionError(
            "ENCRYPTION_KEY is not set. Generate one with: "
            'python -c "import os, base64; '
            'print(base64.urlsafe_b64encode(os.urandom(32)).decode())"'
        )

    key = _try_b64_decode(raw)
    if key is None or len(key) != KEY_SIZE:
        raise EncryptionError(
            "ENCRYPTION_KEY must be a base64-encoded 32-byte value "
            f"(got {len(key) if key is not None else 'non-base64'} bytes). "
            "Regenerate it with base64.urlsafe_b64encode(os.urandom(32))."
        )
    return key


def _try_b64_decode(value: str) -> bytes | None:
    """Attempt url-safe then standard base64 decoding; return None on failure."""
    for decoder in (base64.urlsafe_b64decode, base64.b64decode):
        try:
            return decoder(value)
        except (binascii.Error, ValueError):
            continue
    return None


def encrypt_secret(secret: str) -> str:
    """Encrypt ``secret`` and return a base64 string safe to store in the DB.

    A fresh random nonce is used per call, so encrypting the same plaintext
    twice yields different ciphertext.
    """
    if secret is None:
        raise EncryptionError("Cannot encrypt None.")
    key = _load_key()
    nonce = os.urandom(NONCE_SIZE)
    ciphertext = AESGCM(key).encrypt(nonce, secret.encode("utf-8"), None)
    return base64.b64encode(nonce + ciphertext).decode("ascii")


def decrypt_secret(ciphertext: str) -> str:
    """Decrypt a value produced by :func:`encrypt_secret`."""
    if not ciphertext:
        raise EncryptionError("Cannot decrypt an empty value.")
    key = _load_key()
    try:
        blob = base64.b64decode(ciphertext)
    except (binascii.Error, ValueError) as exc:
        raise EncryptionError("Stored ciphertext is not valid base64.") from exc

    if len(blob) <= NONCE_SIZE:
        raise EncryptionError("Stored ciphertext is too short to be valid.")

    nonce, payload = blob[:NONCE_SIZE], blob[NONCE_SIZE:]
    try:
        plaintext = AESGCM(key).decrypt(nonce, payload, None)
    except InvalidTag as exc:
        # Wrong key or tampered data — never echo the ciphertext back.
        raise EncryptionError(
            "Failed to decrypt secret (wrong ENCRYPTION_KEY or corrupted data)."
        ) from exc
    return plaintext.decode("utf-8")


def mask_secret(secret: str | None) -> str | None:
    """Return a display-safe masked form of a secret, e.g. ``sk-p...wxyz``.

    Returns ``None`` for an absent key (e.g. a local Ollama provider).
    """
    if not secret:
        return None
    if len(secret) <= 8:
        return "****"
    return f"{secret[:4]}...{secret[-4:]}"
