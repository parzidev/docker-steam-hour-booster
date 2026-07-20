from __future__ import annotations

import json
import logging
import queue
import threading
import time
from pathlib import Path
from typing import Any

import requests

from .app import SteamHourService, atomic_write_private, parse_app_ids, read_secret
from .auth import SteamAuthenticationError, normalize_guard_code


LOG = logging.getLogger("steamhour.control")


class GuardCodeBroker:
    """Move Steam Guard codes from the web UI into the blocking auth flow."""

    def __init__(self, timeout: float = 300.0) -> None:
        self.timeout = timeout
        self._codes: queue.Queue[str] = queue.Queue(maxsize=1)

    def prompt(self, _message: str) -> str:
        try:
            return self._codes.get(timeout=self.timeout)
        except queue.Empty as error:
            raise SteamAuthenticationError("Steam Guard code entry timed out") from error

    def submit(self, raw_code: str) -> str:
        code = normalize_guard_code(raw_code)
        if len(code) != 5 or not code.isascii() or not code.isalnum():
            raise ValueError("Steam Guard code must be five letters or numbers")
        try:
            self._codes.put_nowait(code)
        except queue.Full:
            try:
                self._codes.get_nowait()
            except queue.Empty:
                pass
            self._codes.put_nowait(code)
        return code


class SettingsStore:
    def __init__(self, path: Path, fallback_app_ids: tuple[int, ...]) -> None:
        self.path = path
        self.fallback_app_ids = fallback_app_ids

    def load_app_ids(self) -> tuple[int, ...]:
        try:
            payload = json.loads(read_secret(self.path))
            raw_ids = payload["app_ids"]
            if not isinstance(raw_ids, list):
                raise ValueError("app_ids must be a list")
            return parse_app_ids(",".join(str(value) for value in raw_ids))
        except FileNotFoundError:
            return self.fallback_app_ids
        except (KeyError, OSError, TypeError, ValueError, json.JSONDecodeError) as error:
            LOG.warning("Ignoring invalid dashboard settings: %s", error)
            return self.fallback_app_ids

    def save_app_ids(self, app_ids: tuple[int, ...]) -> None:
        payload = json.dumps({"app_ids": list(app_ids)}, sort_keys=True) + "\n"
        atomic_write_private(self.path, payload)


class SteamStoreCatalog:
    def __init__(self, ttl_seconds: float = 21600.0) -> None:
        self.ttl_seconds = ttl_seconds
        self._session = requests.Session()
        self._session.headers.update({"user-agent": "DockerSteamHourBooster/0.2"})
        self._cache: dict[int, tuple[float, dict[str, Any]]] = {}
        self._lock = threading.Lock()
        self._request_lock = threading.Lock()

    def _fetch(self, app_id: int) -> dict[str, Any]:
        fallback = {
            "app_id": app_id,
            "name": f"Steam App {app_id}",
            "image": None,
            "store_url": f"https://store.steampowered.com/app/{app_id}/",
        }
        try:
            response = self._session.get(
                "https://store.steampowered.com/api/appdetails",
                params={"appids": app_id, "l": "english"},
                timeout=8,
            )
            response.raise_for_status()
            entry = response.json().get(str(app_id), {})
            data = entry.get("data") if entry.get("success") else None
            if not isinstance(data, dict):
                return fallback
            name = str(data.get("name") or fallback["name"])
            image = data.get("header_image")
            if not isinstance(image, str) or not image.startswith("https://"):
                image = None
            return {**fallback, "name": name, "image": image}
        except (requests.RequestException, ValueError, TypeError):
            return fallback

    def get_many(self, app_ids: tuple[int, ...]) -> list[dict[str, Any]]:
        now = time.monotonic()
        results: list[dict[str, Any]] = []
        for app_id in app_ids:
            with self._lock:
                cached = self._cache.get(app_id)
            if cached and now - cached[0] < self.ttl_seconds:
                results.append(cached[1])
                continue
            with self._request_lock:
                details = self._fetch(app_id)
            with self._lock:
                self._cache[app_id] = (now, details)
            results.append(details)
        return results


class SteamServiceController:
    def __init__(
        self,
        *,
        username: str,
        fallback_app_ids: tuple[int, ...],
        password_file: Path,
        state_directory: Path,
    ) -> None:
        self.username = username
        self.password_file = password_file
        self.state_directory = state_directory
        self.status_file = state_directory / "status.json"
        self.settings = SettingsStore(state_directory / "settings.json", fallback_app_ids)
        self.catalog = SteamStoreCatalog()
        self._lock = threading.RLock()
        self._service: SteamHourService | None = None
        self._thread: threading.Thread | None = None
        self._broker = GuardCodeBroker()
        self._desired_running = False
        self._started_at: float | None = None

    def _run_service(self, service: SteamHourService) -> None:
        try:
            service.run()
        except Exception:
            LOG.exception("Steam worker exited unexpectedly")
        finally:
            with self._lock:
                if self._service is service:
                    self._service = None
                    self._thread = None

    def start(self) -> bool:
        with self._lock:
            self._desired_running = True
            if self._thread and self._thread.is_alive():
                return False
            app_ids = self.settings.load_app_ids()
            self._broker = GuardCodeBroker()
            service = SteamHourService(
                username=self.username,
                app_ids=app_ids,
                password_file=self.password_file,
                state_directory=self.state_directory,
                code_prompt=self._broker.prompt,
            )
            thread = threading.Thread(
                target=self._run_service,
                args=(service,),
                name="steam-worker",
                daemon=True,
            )
            self._service = service
            self._thread = thread
            self._started_at = time.time()
            thread.start()
            LOG.info("Steam worker started")
            return True

    def stop(self, timeout: float = 40.0) -> bool:
        with self._lock:
            self._desired_running = False
            service = self._service
            thread = self._thread
        if not service or not thread or not thread.is_alive():
            return False
        service.request_stop()
        thread.join(timeout=timeout)
        if thread.is_alive():
            raise RuntimeError("Steam worker did not stop within the timeout")
        LOG.info("Steam worker stopped")
        return True

    def restart(self) -> None:
        self.stop()
        self.start()

    def set_app_ids(self, raw_app_ids: list[int] | tuple[int, ...]) -> tuple[int, ...]:
        app_ids = parse_app_ids(",".join(str(value) for value in raw_app_ids))
        self.settings.save_app_ids(app_ids)
        with self._lock:
            should_restart = self._desired_running
        if should_restart:
            self.restart()
        LOG.info("Configured AppIDs: %s", ", ".join(map(str, app_ids)))
        return app_ids

    def submit_guard_code(self, code: str) -> None:
        status = self._read_worker_status()
        if status.get("state") != "waiting_for_steam_guard":
            raise RuntimeError("The Steam worker is not waiting for a Guard code")
        self._broker.submit(code)
        LOG.info("Steam Guard code submitted from the dashboard")

    def _read_worker_status(self) -> dict[str, Any]:
        try:
            payload = json.loads(self.status_file.read_text(encoding="utf-8"))
            return payload if isinstance(payload, dict) else {}
        except (OSError, ValueError, TypeError):
            return {}

    def snapshot(self) -> dict[str, Any]:
        worker_status = self._read_worker_status()
        app_ids = self.settings.load_app_ids()
        with self._lock:
            thread_alive = bool(self._thread and self._thread.is_alive())
            desired_running = self._desired_running
            started_at = self._started_at
        return {
            "username": self.username,
            "app_ids": list(app_ids),
            "worker": worker_status,
            "worker_alive": thread_alive,
            "desired_running": desired_running,
            "started_at": started_at,
            "uptime_seconds": max(0, int(time.time() - started_at)) if started_at else 0,
        }

    def app_catalog(self) -> list[dict[str, Any]]:
        return self.catalog.get_many(self.settings.load_app_ids())
