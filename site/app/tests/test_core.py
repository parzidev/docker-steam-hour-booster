import tempfile
import time
import unittest
from pathlib import Path

from steamsite.identity import (
    STEAM_ID64_BASE,
    SteamIdentityError,
    parse_canonical_steam_id64,
    parse_steam_input,
)
from steamsite.session import SessionSigner, safe_return_path


class SteamIdentityTests(unittest.TestCase):
    def test_account_id_matches_reference_conversions(self) -> None:
        parsed = parse_steam_input("355971073")
        identity = parsed.value
        self.assertEqual(parsed.kind, "identity")
        self.assertEqual(identity.steam_id64, 76561198316236801)
        self.assertEqual(identity.steam_id2, "STEAM_0:1:177985536")
        self.assertEqual(identity.steam_id3, "[U:1:355971073]")

    def test_accepts_common_id_formats(self) -> None:
        expected = 355971073
        values = (
            "STEAM_0:1:177985536",
            "[U:1:355971073]",
            "U:1:355971073",
            "76561198316236801",
            "https://steamcommunity.com/profiles/76561198316236801/",
        )
        for value in values:
            with self.subTest(value=value):
                self.assertEqual(parse_steam_input(value).value.account_id, expected)

    def test_extracts_vanity_name_from_profile_url(self) -> None:
        parsed = parse_steam_input("https://steamcommunity.com/id/parzidev/")
        self.assertEqual(parsed.kind, "vanity")
        self.assertEqual(parsed.value, "parzidev")

    def test_canonical_steam_id64_requires_exact_public_format(self) -> None:
        identity = parse_canonical_steam_id64("76561198871725127")
        self.assertEqual(identity.account_id, 911459399)
        self.assertEqual(identity.steam_id2, "STEAM_0:1:455729699")
        self.assertEqual(identity.steam_id3, "[U:1:911459399]")
        for value in ("911459399", "76561198871725127x", "076561198871725127"):
            with self.subTest(value=value), self.assertRaises(SteamIdentityError):
                parse_canonical_steam_id64(value)

    def test_rejects_non_steam_urls_and_out_of_range_ids(self) -> None:
        for value in (
            "https://example.com/id/parzidev",
            str(STEAM_ID64_BASE - 1 + 10_000_000_000),
            "",
        ):
            with self.subTest(value=value), self.assertRaises(SteamIdentityError):
                parse_steam_input(value)


class SessionSignerTests(unittest.TestCase):
    def test_signed_session_round_trip_and_purpose_isolation(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            signer = SessionSigner(Path(directory) / "session_key")
            token = signer.issue(
                "steam_session", {"steam_id64": "76561198316236801"}, 60
            )
            payload = signer.verify(token, "steam_session")
            self.assertEqual(payload["steam_id64"], "76561198316236801")
            self.assertIsNone(signer.verify(token, "openid_state"))
            self.assertEqual((Path(directory) / "session_key").stat().st_mode & 0o777, 0o600)

    def test_expired_or_tampered_session_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            signer = SessionSigner(Path(directory) / "session_key")
            expired = signer.issue("steam_session", {}, -1)
            self.assertIsNone(signer.verify(expired, "steam_session"))
            current = signer.issue("steam_session", {}, 60)
            self.assertIsNone(signer.verify(f"{current}x", "steam_session"))

    def test_safe_return_path_rejects_external_destinations(self) -> None:
        self.assertEqual(safe_return_path("/?q=parzidev"), "/?q=parzidev")
        self.assertEqual(safe_return_path("https://evil.example"), "/")
        self.assertEqual(safe_return_path("//evil.example"), "/")


if __name__ == "__main__":
    unittest.main()
