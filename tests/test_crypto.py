from __future__ import annotations

import base64

import pytest
from cryptography.exceptions import InvalidTag
from cryptography.fernet import Fernet

from app.utils.crypto import decrypt_bytes, encrypt_bytes


def test_aes_gcm_round_trip_preserves_legacy_serialized_fields() -> None:
    key = Fernet.generate_key()[:32]
    payload = b"synthetic GLRChain evidence metadata"

    encrypted = encrypt_bytes(key, payload)

    assert set(encrypted) == {"iv", "ciphertext", "tag"}
    assert decrypt_bytes(
        key,
        encrypted["iv"],
        encrypted["ciphertext"],
        encrypted["tag"],
    ) == payload


def test_aes_gcm_rejects_modified_ciphertext() -> None:
    key = b"k" * 32
    encrypted = encrypt_bytes(key, b"authenticated payload")
    ciphertext = bytearray(base64.b64decode(encrypted["ciphertext"]))
    ciphertext[0] ^= 0x01
    encrypted["ciphertext"] = base64.b64encode(ciphertext).decode("ascii")

    with pytest.raises(InvalidTag):
        decrypt_bytes(key, encrypted["iv"], encrypted["ciphertext"], encrypted["tag"])


def test_aes_gcm_rejects_modified_authentication_tag() -> None:
    key = b"k" * 32
    encrypted = encrypt_bytes(key, b"authenticated payload")
    tag = bytearray(base64.b64decode(encrypted["tag"]))
    tag[0] ^= 0x01
    encrypted["tag"] = base64.b64encode(tag).decode("ascii")

    with pytest.raises(InvalidTag):
        decrypt_bytes(key, encrypted["iv"], encrypted["ciphertext"], encrypted["tag"])


def test_aes_gcm_rejects_invalid_key_nonce_tag_and_base64() -> None:
    with pytest.raises(ValueError, match="key must be"):
        encrypt_bytes(b"short", b"payload")

    key = b"k" * 32
    encrypted = encrypt_bytes(key, b"payload")

    with pytest.raises(ValueError, match="nonce must"):
        decrypt_bytes(key, base64.b64encode(b"short").decode(), encrypted["ciphertext"], encrypted["tag"])

    with pytest.raises(ValueError, match="authentication tag"):
        decrypt_bytes(key, encrypted["iv"], encrypted["ciphertext"], base64.b64encode(b"short").decode())

    with pytest.raises(ValueError, match="valid base64"):
        decrypt_bytes(key, "not-base64!", encrypted["ciphertext"], encrypted["tag"])
