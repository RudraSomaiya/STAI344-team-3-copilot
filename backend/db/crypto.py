"""Server-Side Token Encryption Helpers (PRD §9.5 & §12).

Encrypts and decrypts OAuth access/refresh tokens for Wispr Flow and Microsoft Teams
before persisting them in SQLite. Key resolution precedence:
1. `DARN_TOKEN_KEY` environment variable (recommended in production; valid Fernet key).
2. Local key file `.darn_token.key` stored alongside the SQLite database file (for
   persistent dev/test restarts when no env key is set).
3. In-memory fallback key (only for `:memory:` databases).
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, Optional, Union

from cryptography.fernet import Fernet, InvalidToken

_IN_MEMORY_KEY: Optional[bytes] = None


class TokenEncryptionError(ValueError):
    """Raised when token encryption/decryption or key configuration fails."""


def generate_token_key() -> str:
    """Return a newly generated URL-safe base64 Fernet key string."""
    return Fernet.generate_key().decode("ascii")


def _resolve_fernet_key(db_path: Optional[Union[str, Path]] = None) -> bytes:
    """Resolve the active Fernet key bytes without logging or exposing secrets."""
    global _IN_MEMORY_KEY

    env_key = (os.getenv("DARN_TOKEN_KEY") or "").strip()
    if env_key:
        try:
            key_bytes = env_key.encode("ascii")
            Fernet(key_bytes)
            return key_bytes
        except Exception as exc:
            raise TokenEncryptionError("Invalid DARN_TOKEN_KEY format; expected a 32-byte URL-safe base64 Fernet key.") from exc

    target = str(db_path) if db_path is not None else ""
    if not target or target == ":memory:" or target.startswith("file::memory:"):
        if db_path is None:
            from backend.db.connection import get_configured_db_path
            configured = get_configured_db_path(None)
            target = str(configured)

    if target and target != ":memory:" and not target.startswith("file::memory:"):
        key_file = Path(target).resolve().parent / ".darn_token.key"
        key_file.parent.mkdir(parents=True, exist_ok=True)
        if key_file.is_file():
            raw = key_file.read_text(encoding="ascii").strip()
            try:
                key_bytes = raw.encode("ascii")
                Fernet(key_bytes)
                return key_bytes
            except Exception as exc:
                raise TokenEncryptionError("Corrupted local token key file.") from exc
        new_key = Fernet.generate_key()
        key_file.write_text(new_key.decode("ascii"), encoding="ascii")
        try:
            os.chmod(key_file, 0o600)
        except OSError:
            pass
        return new_key

    if _IN_MEMORY_KEY is None:
        _IN_MEMORY_KEY = Fernet.generate_key()
    return _IN_MEMORY_KEY


def encrypt_tokens(
    tokens: Dict[str, Any],
    db_path: Optional[Union[str, Path]] = None,
) -> str:
    """Serialize and encrypt a token dictionary into a Fernet ciphertext string."""
    if not isinstance(tokens, dict):
        raise TokenEncryptionError("Token payload must be a dictionary.")
    key = _resolve_fernet_key(db_path)
    plaintext = json.dumps(tokens, separators=(",", ":")).encode("utf-8")
    return Fernet(key).encrypt(plaintext).decode("ascii")


def decrypt_tokens(
    ciphertext: Optional[str],
    db_path: Optional[Union[str, Path]] = None,
) -> Optional[Dict[str, Any]]:
    """Decrypt a stored Fernet ciphertext back into a token dictionary."""
    if not ciphertext:
        return None
    key = _resolve_fernet_key(db_path)
    try:
        plaintext = Fernet(key).decrypt(ciphertext.encode("ascii"))
        parsed = json.loads(plaintext.decode("utf-8"))
    except (InvalidToken, ValueError, TypeError) as exc:
        raise TokenEncryptionError("Could not decrypt stored integration tokens.") from exc
    if not isinstance(parsed, dict):
        raise TokenEncryptionError("Decrypted token payload is not a dictionary.")
    return parsed
