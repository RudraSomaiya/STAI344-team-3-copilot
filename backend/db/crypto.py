"""Fernet helpers for OAuth tokens at rest (PRD §12).

Uses DARN_TOKEN_KEY from the environment. Never log plaintext tokens.
"""
from __future__ import annotations

import base64
import hashlib
import os
from typing import Optional

from cryptography.fernet import Fernet, InvalidToken


class TokenCryptoError(RuntimeError):
    pass


def _fernet() -> Fernet:
    raw = (os.getenv("DARN_TOKEN_KEY") or "").strip()
    if not raw:
        raise TokenCryptoError("DARN_TOKEN_KEY is not set")
    try:
        return Fernet(raw.encode("ascii"))
    except Exception:
        # Local/dev convenience: derive a Fernet key from any secret string.
        digest = hashlib.sha256(raw.encode("utf-8")).digest()
        return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_secret(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    return _fernet().encrypt(value.encode("utf-8")).decode("utf-8")


def decrypt_secret(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    try:
        return _fernet().decrypt(value.encode("utf-8")).decode("utf-8")
    except (InvalidToken, ValueError) as exc:
        raise TokenCryptoError("Could not decrypt stored token") from exc
