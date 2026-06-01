"""Unit tests for the AES-256-GCM encryption service."""

from __future__ import annotations

import base64

import pytest

from app.config import settings
from app.services import encryption
from app.services.encryption import (
    EncryptionError,
    decrypt_secret,
    encrypt_secret,
    mask_secret,
)


def test_round_trip() -> None:
    secret = "sk-test-abcdef1234567890"
    ciphertext = encrypt_secret(secret)
    assert ciphertext != secret
    assert decrypt_secret(ciphertext) == secret


def test_same_plaintext_yields_different_ciphertext() -> None:
    """A random nonce per call means identical plaintext encrypts differently."""
    secret = "sk-test-abcdef1234567890"
    a = encrypt_secret(secret)
    b = encrypt_secret(secret)
    assert a != b
    assert decrypt_secret(a) == decrypt_secret(b) == secret


def test_mask_secret() -> None:
    assert mask_secret("sk-proj-abcdEFGH1234wxyz") == "sk-p...wxyz"
    assert mask_secret(None) is None
    assert mask_secret("") is None
    assert mask_secret("short") == "****"


def test_missing_key_raises_safe_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "ENCRYPTION_KEY", "")
    with pytest.raises(EncryptionError) as exc:
        encrypt_secret("anything")
    assert "ENCRYPTION_KEY" in str(exc.value)


def test_invalid_key_length_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    short_key = base64.urlsafe_b64encode(b"too-short").decode()
    monkeypatch.setattr(settings, "ENCRYPTION_KEY", short_key)
    with pytest.raises(EncryptionError) as exc:
        encrypt_secret("anything")
    assert "32-byte" in str(exc.value)


def test_wrong_key_fails_to_decrypt(monkeypatch: pytest.MonkeyPatch) -> None:
    ciphertext = encrypt_secret("sk-secret-value")
    # Swap in a different valid key — decryption must fail without leaking data.
    other_key = base64.urlsafe_b64encode(b"another-test-key-32-bytes-long!!").decode()
    monkeypatch.setattr(settings, "ENCRYPTION_KEY", other_key)
    with pytest.raises(EncryptionError) as exc:
        decrypt_secret(ciphertext)
    assert "sk-secret-value" not in str(exc.value)


def test_load_key_accepts_fernet_style_key(monkeypatch: pytest.MonkeyPatch) -> None:
    from cryptography.fernet import Fernet

    monkeypatch.setattr(settings, "ENCRYPTION_KEY", Fernet.generate_key().decode())
    assert len(encryption._load_key()) == 32
