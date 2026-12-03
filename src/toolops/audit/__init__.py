"""Keyed audit hashing.

The audit row stores a keyed HMAC of canonical input, never the input. Raw
inputs, outputs, tokens and CLI stderr never reach logs or the database.
"""

from __future__ import annotations

from pathlib import Path

from ..canonical import hmac_sha256_hex


class AuditLog:
    def __init__(self, key_path: Path) -> None:
        try:
            key = key_path.read_bytes().strip()
        except OSError as exc:
            raise RuntimeError(f"audit key is unreadable: {key_path}") from exc
        if len(key) < 16:
            raise RuntimeError("audit key must be at least 16 bytes")
        self._key = key

    def input_hash(self, input_value: object) -> str:
        return hmac_sha256_hex(self._key, input_value)


__all__ = ["AuditLog"]
