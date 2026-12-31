"""AES-GCM helpers using the maintained cryptography implementation.

Production key custody should use a managed KMS/Secret Manager boundary. This
module accepts raw key bytes only for callers that already control key storage.
"""
import base64
import binascii
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

NONCE_BYTES = 12
TAG_BYTES = 16
VALID_KEY_SIZES = {16, 24, 32}


def _validate_key(key: bytes) -> None:
    if not isinstance(key, bytes) or len(key) not in VALID_KEY_SIZES:
        raise ValueError("AES-GCM key must be 16, 24, or 32 bytes.")


def _decode_base64(value: str, field_name: str) -> bytes:
    try:
        return base64.b64decode(value, validate=True)
    except (binascii.Error, ValueError, TypeError) as exc:
        raise ValueError(f"{field_name} must be valid base64.") from exc


def encrypt_bytes(key: bytes, plaintext: bytes) -> dict[str, str]:
    """Encrypt bytes with AES-GCM and return the legacy base64 field names."""
    _validate_key(key)
    if not isinstance(plaintext, bytes):
        raise TypeError("plaintext must be bytes.")

    nonce = os.urandom(NONCE_BYTES)
    encrypted = AESGCM(key).encrypt(nonce, plaintext, None)
    ciphertext, tag = encrypted[:-TAG_BYTES], encrypted[-TAG_BYTES:]
    return {
        "iv": base64.b64encode(nonce).decode("ascii"),
        "ciphertext": base64.b64encode(ciphertext).decode("ascii"),
        "tag": base64.b64encode(tag).decode("ascii"),
    }


def decrypt_bytes(key: bytes, iv_b64: str, ciphertext_b64: str, tag_b64: str) -> bytes:
    """Authenticate and decrypt bytes; InvalidTag is propagated on tampering."""
    _validate_key(key)
    nonce = _decode_base64(iv_b64, "iv")
    ciphertext = _decode_base64(ciphertext_b64, "ciphertext")
    tag = _decode_base64(tag_b64, "tag")
    if len(nonce) != NONCE_BYTES:
        raise ValueError("AES-GCM nonce must be exactly 12 bytes.")
    if len(tag) != TAG_BYTES:
        raise ValueError("AES-GCM authentication tag must be exactly 16 bytes.")
    return AESGCM(key).decrypt(nonce, ciphertext + tag, None)
