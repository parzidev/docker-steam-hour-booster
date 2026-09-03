from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import unquote, urlparse


STEAM_ID64_BASE = 76561197960265728
MAX_ACCOUNT_ID = 0xFFFFFFFF
STEAM_COMMUNITY_HOSTS = {"steamcommunity.com", "www.steamcommunity.com"}


class SteamIdentityError(ValueError):
    pass


@dataclass(frozen=True)
class SteamIdentity:
    account_id: int

    def __post_init__(self) -> None:
        if not 0 <= self.account_id <= MAX_ACCOUNT_ID:
            raise SteamIdentityError("Steam account ID is out of range")

    @property
    def steam_id64(self) -> int:
        return STEAM_ID64_BASE + self.account_id

    @property
    def steam_id3(self) -> str:
        return f"[U:1:{self.account_id}]"

    @property
    def steam_id2(self) -> str:
        return f"STEAM_0:{self.account_id % 2}:{self.account_id // 2}"

    @property
    def profile_permalink(self) -> str:
        return f"https://steamcommunity.com/profiles/{self.steam_id64}"

    def as_dict(self) -> dict[str, object]:
        return {
            "steam_id": self.steam_id2,
            "steam_id3": self.steam_id3,
            "account_id": self.account_id,
            "steam_id64": str(self.steam_id64),
            "profile_permalink": self.profile_permalink,
        }


@dataclass(frozen=True)
class ParsedSteamInput:
    kind: str
    value: SteamIdentity | str


def _identity_from_steam64(raw_value: int) -> SteamIdentity:
    account_id = raw_value - STEAM_ID64_BASE
    if not 0 <= account_id <= MAX_ACCOUNT_ID:
        raise SteamIdentityError("Geçerli bir bireysel SteamID64 gir")
    return SteamIdentity(account_id)


def parse_canonical_steam_id64(raw_value: str) -> SteamIdentity:
    if not re.fullmatch(r"[0-9]{17}", raw_value):
        raise SteamIdentityError("Geçerli bir SteamID64 gir")
    identity = _identity_from_steam64(int(raw_value))
    if str(identity.steam_id64) != raw_value:
        raise SteamIdentityError("Geçerli bir SteamID64 gir")
    return identity


def parse_steam_input(raw_value: str) -> ParsedSteamInput:
    value = raw_value.strip()
    if not value or len(value) > 200:
        raise SteamIdentityError("Steam profil URL'si veya ID gir")

    if value.lower().startswith(("steamcommunity.com/", "www.steamcommunity.com/")):
        value = f"https://{value}"

    if "://" in value:
        parsed = urlparse(value)
        if parsed.scheme not in {"http", "https"} or parsed.hostname not in STEAM_COMMUNITY_HOSTS:
            raise SteamIdentityError("Yalnızca steamcommunity.com profil URL'leri desteklenir")
        parts = [unquote(part) for part in parsed.path.split("/") if part]
        if len(parts) < 2:
            raise SteamIdentityError("Steam profil URL'si eksik")
        if parts[0].lower() == "profiles" and parts[1].isascii() and parts[1].isdigit():
            return ParsedSteamInput("identity", _identity_from_steam64(int(parts[1])))
        if parts[0].lower() == "id" and re.fullmatch(r"[A-Za-z0-9_-]{2,64}", parts[1]):
            return ParsedSteamInput("vanity", parts[1])
        raise SteamIdentityError("Desteklenmeyen Steam profil URL'si")

    steam2 = re.fullmatch(r"STEAM_[0-5]:([01]):([0-9]+)", value, re.IGNORECASE)
    if steam2:
        account_id = int(steam2.group(2)) * 2 + int(steam2.group(1))
        return ParsedSteamInput("identity", SteamIdentity(account_id))

    steam3 = re.fullmatch(r"\[?U:1:([0-9]+)\]?", value, re.IGNORECASE)
    if steam3:
        return ParsedSteamInput("identity", SteamIdentity(int(steam3.group(1))))

    if value.isascii() and value.isdigit():
        numeric = int(value)
        if numeric >= STEAM_ID64_BASE:
            return ParsedSteamInput("identity", parse_canonical_steam_id64(value))
        return ParsedSteamInput("identity", SteamIdentity(numeric))

    if re.fullmatch(r"[A-Za-z0-9_-]{2,64}", value):
        return ParsedSteamInput("vanity", value)

    raise SteamIdentityError("Steam URL, SteamID64, SteamID3 veya hesap ID'si gir")
