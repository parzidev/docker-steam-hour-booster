from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import threading
import time
from collections import defaultdict, deque
from pathlib import Path

from .app import atomic_write_private, read_secret


def _b64encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).decode("ascii").rstrip("=")


def _b64decode(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


class DashboardAuth:
    def __init__(
        self,
        *,
        username: str,
        password_file: Path,
        state_directory: Path,
        session_seconds: int = 43200,
    ) -> None:
        self.username = username
        self.password_file = password_file
        self.session_seconds = session_seconds
        self.key_file = state_directory / "web_session_key"
        self._key = self._load_or_create_key()

    def _load_or_create_key(self) -> bytes:
        try:
            return bytes.fromhex(read_secret(self.key_file))
        except FileNotFoundError:
            key = secrets.token_bytes(32)
            atomic_write_private(self.key_file, key.hex())
            return key
        except ValueError as error:
            raise RuntimeError("Dashboard session key is invalid") from error

    def verify_credentials(self, username: str, password: str) -> bool:
        try:
            expected_password = read_secret(self.password_file)
        except (OSError, ValueError):
            return False
        return hmac.compare_digest(username, self.username) and hmac.compare_digest(
            password, expected_password
        )

    def issue_session(self) -> str:
        payload = json.dumps(
            {
                "exp": int(time.time()) + self.session_seconds,
                "nonce": secrets.token_urlsafe(12),
                "username": self.username,
            },
            separators=(",", ":"),
            sort_keys=True,
        ).encode("utf-8")
        encoded = _b64encode(payload)
        signature = _b64encode(hmac.new(self._key, encoded.encode(), hashlib.sha256).digest())
        return f"{encoded}.{signature}"

    def verify_session(self, token: str | None) -> bool:
        if not token or token.count(".") != 1:
            return False
        encoded, supplied_signature = token.split(".", 1)
        expected_signature = _b64encode(
            hmac.new(self._key, encoded.encode(), hashlib.sha256).digest()
        )
        if not hmac.compare_digest(supplied_signature, expected_signature):
            return False
        try:
            payload = json.loads(_b64decode(encoded))
            return (
                payload.get("username") == self.username
                and int(payload.get("exp", 0)) > int(time.time())
            )
        except (ValueError, TypeError, json.JSONDecodeError):
            return False

    def csrf_token(self, session_token: str) -> str:
        return _b64encode(
            hmac.new(self._key, f"csrf:{session_token}".encode(), hashlib.sha256).digest()
        )

    def verify_csrf(self, session_token: str, supplied_token: str | None) -> bool:
        if not supplied_token:
            return False
        return hmac.compare_digest(supplied_token, self.csrf_token(session_token))


class BearerTokenAuth:
    def __init__(self, token_file: Path, *, minimum_length: int = 32) -> None:
        token = read_secret(token_file)
        if len(token) < minimum_length:
            raise ValueError("Remote API token is too short")
        self._token = token

    def verify(self, authorization: str | None) -> bool:
        if not authorization:
            return False
        scheme, separator, supplied_token = authorization.partition(" ")
        if not separator or scheme.lower() != "bearer" or not supplied_token:
            return False
        return hmac.compare_digest(supplied_token.strip(), self._token)


class LoginRateLimiter:
    def __init__(self, max_failures: int = 5, window_seconds: int = 300) -> None:
        self.max_failures = max_failures
        self.window_seconds = window_seconds
        self._failures: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allowed(self, identity: str) -> bool:
        now = time.monotonic()
        with self._lock:
            failures = self._failures[identity]
            while failures and now - failures[0] > self.window_seconds:
                failures.popleft()
            return len(failures) < self.max_failures

    def record_failure(self, identity: str) -> None:
        with self._lock:
            self._failures[identity].append(time.monotonic())

    def clear(self, identity: str) -> None:
        with self._lock:
            self._failures.pop(identity, None)
