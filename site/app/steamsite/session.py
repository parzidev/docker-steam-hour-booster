from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import tempfile
import time
from pathlib import Path
from typing import Any


def _encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).decode("ascii").rstrip("=")


def _decode(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def _atomic_private_write(path: Path, value: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    descriptor, temporary_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    temporary_path = Path(temporary_name)
    try:
        os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(value)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary_path, path)
    finally:
        temporary_path.unlink(missing_ok=True)


class SessionSigner:
    def __init__(self, key_file: Path) -> None:
        self.key_file = key_file
        self.key = self._load_or_create_key()

    def _load_or_create_key(self) -> bytes:
        try:
            value = self.key_file.read_text(encoding="ascii").strip()
            key = bytes.fromhex(value)
            if len(key) != 32:
                raise ValueError
            return key
        except FileNotFoundError:
            key = secrets.token_bytes(32)
            _atomic_private_write(self.key_file, key.hex())
            return key
        except (OSError, ValueError) as error:
            raise RuntimeError("Site session key is invalid") from error

    def issue(self, purpose: str, payload: dict[str, Any], ttl_seconds: int) -> str:
        body = {
            **payload,
            "purpose": purpose,
            "exp": int(time.time()) + ttl_seconds,
            "nonce": secrets.token_urlsafe(12),
        }
        encoded = _encode(
            json.dumps(body, separators=(",", ":"), sort_keys=True).encode("utf-8")
        )
        signature = _encode(
            hmac.new(self.key, encoded.encode("ascii"), hashlib.sha256).digest()
        )
        return f"{encoded}.{signature}"

    def verify(self, token: str | None, purpose: str) -> dict[str, Any] | None:
        if not token or token.count(".") != 1:
            return None
        encoded, supplied_signature = token.split(".", 1)
        expected_signature = _encode(
            hmac.new(self.key, encoded.encode("ascii"), hashlib.sha256).digest()
        )
        if not hmac.compare_digest(supplied_signature, expected_signature):
            return None
        try:
            payload = json.loads(_decode(encoded))
            if payload.get("purpose") != purpose:
                return None
            if int(payload.get("exp", 0)) <= int(time.time()):
                return None
            return payload
        except (ValueError, TypeError, json.JSONDecodeError):
            return None


def safe_return_path(raw_value: str | None) -> str:
    value = raw_value or "/"
    if not value.startswith("/") or value.startswith("//") or "\\" in value:
        return "/"
    return value[:300]
