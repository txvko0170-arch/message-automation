"""Encrypted storage for the Rubika bot token.

The token is encrypted with Fernet (AES-128 + HMAC) using a key file that
is created with mode ``0600`` in the app data directory.  The token is
never written to logs, exports or the source tree.
"""

from __future__ import annotations

import os
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken


class SecretStore:
    """Stores one encrypted secret on disk."""

    def __init__(self, secret_path: Path, key_path: Path):
        self.secret_path = Path(secret_path)
        self.key_path = Path(key_path)

    def _load_key(self) -> bytes:
        if self.key_path.exists():
            return self.key_path.read_bytes()
        self.key_path.parent.mkdir(parents=True, exist_ok=True)
        key = Fernet.generate_key()
        # Create with restrictive permissions from the start.
        fd = os.open(self.key_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "wb") as handle:
            handle.write(key)
        return key

    def save(self, token: str) -> None:
        """Encrypt and write ``token``."""
        token = token.strip()
        if not token:
            raise ValueError("empty token")
        blob = Fernet(self._load_key()).encrypt(token.encode("utf-8"))
        self.secret_path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(self.secret_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "wb") as handle:
            handle.write(blob)

    def load(self) -> str | None:
        """Return the stored token, or ``None`` if absent or unreadable."""
        if not self.secret_path.exists() or not self.key_path.exists():
            return None
        try:
            blob = self.secret_path.read_bytes()
            return Fernet(self._load_key()).decrypt(blob).decode("utf-8")
        except (InvalidToken, OSError, ValueError):
            return None

    def clear(self) -> None:
        """Delete the stored token (the key stays for future sessions)."""
        self.secret_path.unlink(missing_ok=True)

    def has_secret(self) -> bool:
        return self.secret_path.exists()


def mask_token(token: str | None) -> str:
    """Show only the edges of a token, for status labels."""
    if not token:
        return "—"
    if len(token) <= 8:
        return "*" * len(token)
    return f"{token[:4]}…{token[-4:]}"
