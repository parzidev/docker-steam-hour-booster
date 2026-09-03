import tempfile
import unittest
import base64
import json
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from steam.core.cm import CMClient
from steamhour.app import (
    SteamHourService,
    atomic_write_private,
    parse_achievement_catalog,
    parse_app_ids,
    read_secret,
)
from steamhour.auth import normalize_guard_code, validate_client_refresh_token
from steamhour.client import ModernSteamClient, TimedTCPConnection
from steamhour.control import GuardCodeBroker, SettingsStore, worker_status_is_stale
from steamhour.security import BearerTokenAuth, DashboardAuth, LoginRateLimiter
from steamhour.web import (
    normalize_web_root_path,
    remote_status_payload,
    updated_remote_app_ids,
)


class ParseAppIdsTests(unittest.TestCase):
    def test_parses_deduplicates_and_preserves_order(self) -> None:
        self.assertEqual(parse_app_ids("367520, 1030300 367520"), (367520, 1030300))

    def test_rejects_non_numeric_app_id(self) -> None:
        with self.assertRaises(ValueError):
            parse_app_ids("367520,not-an-id")

    def test_rejects_more_than_32_games(self) -> None:
        with self.assertRaises(ValueError):
            parse_app_ids(",".join(str(value) for value in range(1, 34)))


class WebRootPathTests(unittest.TestCase):
    def test_normalizes_root_and_nested_paths(self) -> None:
        self.assertEqual(normalize_web_root_path(""), "")
        self.assertEqual(normalize_web_root_path("/"), "")
        self.assertEqual(normalize_web_root_path(" /hour/ "), "/hour")
        self.assertEqual(normalize_web_root_path("/tools/steam"), "/tools/steam")

    def test_rejects_unsafe_or_relative_paths(self) -> None:
        for value in ("hour", "/hour/../admin", "/hour?debug=1", "//hour"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                normalize_web_root_path(value)


class SecretTests(unittest.TestCase):
    def test_private_round_trip_preserves_spaces(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "secret"
            atomic_write_private(path, " value with spaces ")
            self.assertEqual(read_secret(path), " value with spaces ")
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)


class RefreshTokenTests(unittest.TestCase):
    @staticmethod
    def token(payload: dict) -> str:
        encoded = base64.urlsafe_b64encode(json.dumps(payload).encode()).decode().rstrip("=")
        return f"header.{encoded}.signature"

    def test_accepts_client_refresh_token(self) -> None:
        token = self.token(
            {
                "iss": "steam",
                "sub": "76561198000000000",
                "aud": ["client", "derive"],
                "exp": int(time.time()) + 3600,
            }
        )
        self.assertEqual(validate_client_refresh_token(token)["sub"], "76561198000000000")

    def test_rejects_web_token(self) -> None:
        token = self.token(
            {
                "iss": "steam",
                "sub": "76561198000000000",
                "aud": ["web", "derive"],
                "exp": int(time.time()) + 3600,
            }
        )
        with self.assertRaises(ValueError):
            validate_client_refresh_token(token)


class SteamConnectionRecoveryTests(unittest.TestCase):
    def test_tcp_connection_sets_a_finite_timeout(self) -> None:
        connection = TimedTCPConnection(7.5)
        connection._new_socket()
        try:
            self.assertEqual(connection.socket.gettimeout(), 7.5)
        finally:
            connection.socket.close()

    def test_tcp_connection_clears_timeout_after_handshake(self) -> None:
        connection = TimedTCPConnection(7.5)
        connection._new_socket()
        with patch.object(TimedTCPConnection.__mro__[1], "connect", return_value=True):
            self.assertTrue(connection.connect(("127.0.0.1", 27017)))
        self.assertIsNone(connection.socket.gettimeout())
        connection.socket.close()

    def test_client_bounds_default_cm_connection_attempts(self) -> None:
        client = ModernSteamClient(cm_connect_attempts=3)
        with patch.object(CMClient, "connect", return_value=True) as connect:
            self.assertTrue(client.connect())
        connect.assert_called_once_with(client, retry=3, delay=0)


class AchievementViewerTests(unittest.TestCase):
    @staticmethod
    def response(*, achieved: bool = False):
        return SimpleNamespace(
            schema=b"schema",
            stats=[SimpleNamespace(stat_id=1, stat_value=1 if achieved else 0)],
            achievement_blocks=[
                SimpleNamespace(achievement_id=1, unlock_time=[123 if achieved else 0])
            ],
        )

    @staticmethod
    def schema():
        return {
            "367520": {
                "stats": {
                    "1": {
                        "id": "1",
                        "type": "4",
                        "bits": {
                            "0": {
                                "bit": "0",
                                "name": "FIRST_WIN",
                                "display": {
                                    "name": {"english": "First Win"},
                                    "desc": {"english": "Win once."},
                                    "hidden": "0",
                                    "icon": "color.jpg",
                                    "icon_gray": "gray.jpg",
                                },
                            }
                        },
                    }
                }
            }
        }

    def test_parses_schema_and_current_achievement_state(self) -> None:
        with patch("steamhour.app.vdf.binary_loads", return_value=self.schema()):
            result = parse_achievement_catalog(367520, self.response(achieved=True))
        self.assertTrue(result["achievements"][0]["achieved"])
        self.assertEqual(result["achievements"][0]["name"], "First Win")
        self.assertIn("color.jpg", result["achievements"][0]["icon"])


class WorkerStatusHealthTests(unittest.TestCase):
    def test_running_status_becomes_stale(self) -> None:
        self.assertFalse(
            worker_status_is_stale(
                {"state": "running", "updated_at": 950}, now=1000
            )
        )
        self.assertTrue(
            worker_status_is_stale(
                {"state": "running", "updated_at": 900}, now=1000
            )
        )

    def test_reconnect_deadline_includes_scheduled_backoff(self) -> None:
        status = {
            "state": "reconnecting",
            "updated_at": 1000,
            "retry_in_seconds": 300,
        }
        self.assertFalse(worker_status_is_stale(status, now=1350))
        self.assertTrue(worker_status_is_stale(status, now=1361))

    def test_session_conflict_deadline_includes_scheduled_backoff(self) -> None:
        status = {
            "state": "session_conflict",
            "updated_at": 1000,
            "retry_in_seconds": 120,
        }
        self.assertFalse(worker_status_is_stale(status, now=1179))
        self.assertTrue(worker_status_is_stale(status, now=1181))

    def test_guard_wait_is_not_treated_as_stale(self) -> None:
        self.assertFalse(
            worker_status_is_stale(
                {"state": "waiting_for_steam_guard", "updated_at": 1}, now=1000
            )
        )


class GuardCodeTests(unittest.TestCase):
    def test_normalizes_mobile_code(self) -> None:
        self.assertEqual(normalize_guard_code(" a1b2c\n"), "A1B2C")

    def test_broker_normalizes_submitted_code(self) -> None:
        broker = GuardCodeBroker(timeout=0.1)
        broker.submit(" a1b2c ")
        self.assertEqual(broker.prompt("ignored"), "A1B2C")

    def test_broker_rejects_invalid_code(self) -> None:
        with self.assertRaises(ValueError):
            GuardCodeBroker().submit("123")


class SettingsStoreTests(unittest.TestCase):
    def test_uses_fallback_then_persists_private_settings(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.json"
            store = SettingsStore(path, (367520,))
            self.assertEqual(store.load_app_ids(), (367520,))
            store.save_app_ids((367520, 1030300))
            self.assertEqual(store.load_app_ids(), (367520, 1030300))
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)


class DashboardAuthTests(unittest.TestCase):
    def test_session_and_csrf_round_trip(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            state_directory = Path(directory)
            password_file = state_directory / "dashboard_password"
            atomic_write_private(password_file, "correct horse battery staple")
            auth = DashboardAuth(
                username="admin",
                password_file=password_file,
                state_directory=state_directory,
                session_seconds=60,
            )
            self.assertTrue(auth.verify_credentials("admin", "correct horse battery staple"))
            self.assertFalse(auth.verify_credentials("admin", "wrong"))
            session = auth.issue_session()
            self.assertTrue(auth.verify_session(session))
            csrf = auth.csrf_token(session)
            self.assertTrue(auth.verify_csrf(session, csrf))
            self.assertFalse(auth.verify_csrf(session, "wrong"))

    def test_rate_limiter_blocks_after_repeated_failures(self) -> None:
        limiter = LoginRateLimiter(max_failures=2, window_seconds=60)
        self.assertTrue(limiter.allowed("client"))
        limiter.record_failure("client")
        limiter.record_failure("client")
        self.assertFalse(limiter.allowed("client"))
        limiter.clear("client")
        self.assertTrue(limiter.allowed("client"))


class RemoteApiAuthTests(unittest.TestCase):
    def test_bearer_token_requires_exact_private_secret(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            token_file = Path(directory) / "remote_api_token"
            atomic_write_private(token_file, "a" * 64)
            auth = BearerTokenAuth(token_file)
            self.assertTrue(auth.verify(f"Bearer {'a' * 64}"))
            self.assertTrue(auth.verify(f"bearer {'a' * 64}"))
            self.assertFalse(auth.verify(None))
            self.assertFalse(auth.verify(f"Token {'a' * 64}"))
            self.assertFalse(auth.verify(f"Bearer {'b' * 64}"))

    def test_rejects_short_remote_api_token(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            token_file = Path(directory) / "remote_api_token"
            atomic_write_private(token_file, "short")
            with self.assertRaises(ValueError):
                BearerTokenAuth(token_file)

    def test_remote_status_exposes_only_bot_safe_worker_data(self) -> None:
        payload = remote_status_payload(
            {
                "username": "private-login",
                "app_ids": [367520, 1030300],
                "worker": {"state": "running", "updated_at": 1234},
                "worker_alive": True,
                "worker_stale": False,
                "desired_running": True,
                "uptime_seconds": 99,
                "worker_status_age_seconds": 2,
            }
        )
        self.assertTrue(payload["ok"])
        self.assertTrue(payload["idling"])
        self.assertNotIn("username", payload)
        self.assertNotIn("logs", payload)

    def test_remote_app_add_and_remove_are_idempotent(self) -> None:
        current = [367520, 1030300]
        self.assertEqual(
            updated_remote_app_ids(current, "add", 1206560),
            ([367520, 1030300, 1206560], True),
        )
        self.assertEqual(
            updated_remote_app_ids(current, "add", 367520),
            (current, False),
        )
        self.assertEqual(
            updated_remote_app_ids(current, "remove", 367520),
            ([1030300], True),
        )
        self.assertEqual(
            updated_remote_app_ids(current, "remove", 1206560),
            (current, False),
        )

    def test_remote_app_remove_keeps_at_least_one_game(self) -> None:
        with self.assertRaises(ValueError):
            updated_remote_app_ids([367520], "remove", 367520)

    def test_remote_app_add_enforces_maximum(self) -> None:
        with self.assertRaises(ValueError):
            updated_remote_app_ids(list(range(1, 33)), "add", 100)


if __name__ == "__main__":
    unittest.main()
