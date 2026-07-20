import tempfile
import unittest
import base64
import json
import time
from pathlib import Path

from steamhour.app import atomic_write_private, parse_app_ids, read_secret
from steamhour.auth import normalize_guard_code, validate_client_refresh_token
from steamhour.control import GuardCodeBroker, SettingsStore
from steamhour.security import DashboardAuth, LoginRateLimiter


class ParseAppIdsTests(unittest.TestCase):
    def test_parses_deduplicates_and_preserves_order(self) -> None:
        self.assertEqual(parse_app_ids("367520, 1030300 367520"), (367520, 1030300))

    def test_rejects_non_numeric_app_id(self) -> None:
        with self.assertRaises(ValueError):
            parse_app_ids("367520,not-an-id")

    def test_rejects_more_than_32_games(self) -> None:
        with self.assertRaises(ValueError):
            parse_app_ids(",".join(str(value) for value in range(1, 34)))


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


if __name__ == "__main__":
    unittest.main()
