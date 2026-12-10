"""Minimal password hashing for MVP auth.

Uses stdlib PBKDF2-SHA256. Legacy plaintext values still verify so existing
rows keep working until reset/register rewrites them.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets

_SCHEME = "pbkdf2_sha256"
_ITERATIONS = 120_000
_SALT_BYTES = 16


def hash_password(plain: str) -> str:
    if not plain:
        raise ValueError("password must not be empty")
    salt = secrets.token_hex(_SALT_BYTES)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        plain.encode("utf-8"),
        salt.encode("utf-8"),
        _ITERATIONS,
    ).hex()
    return f"{_SCHEME}${_ITERATIONS}${salt}${digest}"


def verify_password(plain: str, stored: str | None) -> bool:
    if not plain or not stored:
        return False
    if stored.startswith(f"{_SCHEME}$"):
        parts = stored.split("$", 3)
        if len(parts) != 4:
            return False
        _, iter_raw, salt, expected = parts
        try:
            iterations = int(iter_raw)
        except ValueError:
            return False
        actual = hashlib.pbkdf2_hmac(
            "sha256",
            plain.encode("utf-8"),
            salt.encode("utf-8"),
            iterations,
        ).hex()
        return hmac.compare_digest(actual, expected)
    # Legacy MVP plaintext rows (pre-hash).
    return hmac.compare_digest(stored, plain)


def looks_hashed(stored: str | None) -> bool:
    return bool(stored) and stored.startswith(f"{_SCHEME}$")
