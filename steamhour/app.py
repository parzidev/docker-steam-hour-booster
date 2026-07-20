from __future__ import annotations

import json
import logging
import os
import random
import re
import signal
import stat
import tempfile
import time
from pathlib import Path
from threading import Event
from typing import Callable

import gevent
from steam.enums import EResult

from .auth import SteamAuthenticationError, SteamAuthenticator, validate_client_refresh_token
from .client import ModernSteamClient


LOG = logging.getLogger("steamhour")


def parse_app_ids(raw_value: str) -> tuple[int, ...]:
    """Parse and validate a comma/space-separated Steam AppID list."""
    values = [item for item in re.split(r"[\s,]+", raw_value.strip()) if item]
    if not values:
        raise ValueError("STEAM_APP_IDS must contain at least one AppID")

    app_ids: list[int] = []
    seen: set[int] = set()
    for value in values:
        if not value.isascii() or not value.isdecimal():
            raise ValueError(f"Invalid Steam AppID: {value!r}")
        app_id = int(value)
        if not 1 <= app_id <= 0xFFFFFFFF:
            raise ValueError(f"Steam AppID is out of range: {app_id}")
        if app_id not in seen:
            seen.add(app_id)
            app_ids.append(app_id)

    if len(app_ids) > 32:
        raise ValueError("A maximum of 32 AppIDs is supported per account")
    return tuple(app_ids)


def read_secret(path: Path) -> str:
    """Read a non-empty secret while rejecting group/world-readable files."""
    file_stat = path.stat()
    mode = stat.S_IMODE(file_stat.st_mode)
    if mode & 0o077:
        raise PermissionError(f"Secret file {path} must not be accessible by group/others")

    value = path.read_text(encoding="utf-8").rstrip("\r\n")
    if not value:
        raise ValueError(f"Secret file {path} is empty")
    return value


def atomic_write_private(path: Path, value: str) -> None:
    """Atomically write a UTF-8 value with mode 0600."""
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    file_descriptor, temporary_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    temporary_path = Path(temporary_name)
    try:
        os.fchmod(file_descriptor, 0o600)
        with os.fdopen(file_descriptor, "w", encoding="utf-8") as handle:
            handle.write(value)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary_path, path)
    finally:
        temporary_path.unlink(missing_ok=True)


class SteamHourService:
    def __init__(
        self,
        username: str,
        app_ids: tuple[int, ...],
        password_file: Path,
        state_directory: Path,
        code_prompt: Callable[[str], str] = input,
    ) -> None:
        self.username = username
        self.app_ids = app_ids
        self.password_file = password_file
        self.state_directory = state_directory
        self.refresh_token_file = state_directory / "refresh_token"
        self.machine_token_file = state_directory / "machine_token"
        self.status_file = state_directory / "status.json"
        self.code_prompt = code_prompt
        self.stop_requested = Event()
        self.client: ModernSteamClient | None = None

    def request_stop(self) -> None:
        self.stop_requested.set()

    def _write_status(self, state_name: str, **details: object) -> None:
        payload = {
            "state": state_name,
            "updated_at": int(time.time()),
            "username": self.username,
            "app_ids": list(self.app_ids),
            **details,
        }
        atomic_write_private(self.status_file, json.dumps(payload, sort_keys=True) + "\n")

    def _load_private_value(self, path: Path) -> str | None:
        try:
            return read_secret(path)
        except FileNotFoundError:
            return None
        except (OSError, ValueError) as error:
            LOG.warning("Ignoring unusable private state file: %s", error)
            return None

    def _save_private_value(self, path: Path, value: str | None) -> None:
        if not value:
            return
        atomic_write_private(path, value)

    def _load_refresh_token(self) -> str | None:
        token = self._load_private_value(self.refresh_token_file)
        if token:
            try:
                validate_client_refresh_token(token)
            except ValueError as error:
                LOG.warning("Ignoring invalid saved Steam session: %s", error)
                self.refresh_token_file.unlink(missing_ok=True)
                return None
        return token

    def _create_client(self) -> ModernSteamClient:
        client = ModernSteamClient()
        client.set_credential_location(str(self.state_directory))

        def on_connected() -> None:
            LOG.info("Connected to the Steam network")

        def on_disconnected() -> None:
            if not self.stop_requested.is_set():
                LOG.warning("Disconnected from the Steam network")

        def on_error(result: object) -> None:
            LOG.warning("Steam logon result: %r", result)

        client.on(client.EVENT_CONNECTED, on_connected)
        client.on(client.EVENT_DISCONNECTED, on_disconnected)
        client.on(client.EVENT_ERROR, on_error)
        return client

    def _authentication_status(self, state_name: str, method: str) -> None:
        LOG.info("Steam authentication: %s", method)
        self._write_status(state_name, method=method)

    def _login(self, client: ModernSteamClient) -> EResult:
        refresh_token = self._load_refresh_token()
        if refresh_token:
            LOG.info("Trying the saved Steam refresh token")
            return client.login_with_refresh_token(refresh_token)

        machine_token = self._load_private_value(self.machine_token_file)
        password = read_secret(self.password_file)
        LOG.info("Modern password authentication started; Steam Guard may be requested")
        authentication = SteamAuthenticator().authenticate(
            self.username,
            password,
            machine_token,
            code_prompt=self.code_prompt,
            status_callback=self._authentication_status,
        )
        self._save_private_value(self.refresh_token_file, authentication.refresh_token)
        self._save_private_value(self.machine_token_file, authentication.machine_token)
        LOG.info("Saved the Steam refresh token")
        return client.login_with_refresh_token(authentication.refresh_token)

    def _stop_client(self, client: ModernSteamClient) -> None:
        try:
            if client.logged_on:
                client.games_played([])
                client.sleep(0.2)
                client.logout()
            elif client.connected:
                client.disconnect()
        except Exception:
            LOG.exception("Error while closing the Steam session")

    def _interruptible_sleep(self, seconds: float) -> None:
        deadline = time.monotonic() + seconds
        while not self.stop_requested.is_set() and time.monotonic() < deadline:
            gevent.sleep(min(1.0, max(0.0, deadline - time.monotonic())))

    def run(self) -> int:
        self.state_directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        reconnect_delay = 5.0
        self._write_status("starting")

        while not self.stop_requested.is_set():
            client = self._create_client()
            self.client = client

            try:
                result = self._login(client)
                if result != EResult.OK:
                    LOG.error("Steam login failed: %r", result)
                    self._write_status("login_failed", result=repr(result))
                else:
                    client.games_played(list(self.app_ids))
                    LOG.info("Idling AppIDs: %s", ", ".join(map(str, self.app_ids)))
                    self._write_status("running")
                    reconnect_delay = 5.0

                    while (
                        not self.stop_requested.is_set()
                        and client.connected
                        and client.logged_on
                    ):
                        client.sleep(15.0)
                        if client.connected and client.logged_on:
                            self._write_status("running")
            except (EOFError, KeyboardInterrupt):
                LOG.warning("Interactive authentication input was closed")
                self.request_stop()
            except SteamAuthenticationError as error:
                LOG.error("Steam authentication failed: %s", error)
                self._write_status("authentication_failed", eresult=error.eresult)
            except Exception:
                LOG.exception("Unhandled Steam client error")
                self._write_status("error")
            finally:
                self._stop_client(client)
                self.client = None

            if not self.stop_requested.is_set():
                delay = reconnect_delay * random.uniform(0.8, 1.2)
                LOG.info("Retrying in %.0f seconds", delay)
                self._write_status("reconnecting", retry_in_seconds=round(delay))
                self._interruptible_sleep(delay)
                reconnect_delay = min(reconnect_delay * 2, 300.0)

        self._write_status("stopped")
        LOG.info("Steam hour service stopped cleanly")
        return 0


def configure_logging() -> None:
    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", "INFO").upper(),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    logging.getLogger("steam").setLevel(logging.WARNING)
    logging.getLogger("CMClient").setLevel(logging.WARNING)
    logging.getLogger("SteamClient").setLevel(logging.WARNING)


def main() -> int:
    os.umask(0o077)
    configure_logging()

    username = os.environ.get("STEAM_USERNAME", "").strip()
    if not username:
        raise SystemExit("STEAM_USERNAME is required")

    app_ids = parse_app_ids(os.environ.get("STEAM_APP_IDS", ""))
    service = SteamHourService(
        username=username,
        app_ids=app_ids,
        password_file=Path(os.getenv("STEAM_PASSWORD_FILE", "/run/secrets/steam_password")),
        state_directory=Path(os.getenv("STEAM_STATE_DIR", "/state")),
    )

    def handle_signal(signum: int, _frame: object) -> None:
        LOG.info("Received signal %s; shutting down", signum)
        service.request_stop()

    signal.signal(signal.SIGTERM, handle_signal)
    signal.signal(signal.SIGINT, handle_signal)
    return service.run()


if __name__ == "__main__":
    raise SystemExit(main())
