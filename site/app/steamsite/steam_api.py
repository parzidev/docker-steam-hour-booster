from __future__ import annotations

import threading
import time
from datetime import datetime, timezone
from typing import Any, Callable

import requests

from .identity import ParsedSteamInput, SteamIdentity, SteamIdentityError, parse_steam_input


PERSONA_STATES = {
    0: "Çevrimdışı",
    1: "Çevrimiçi",
    2: "Meşgul",
    3: "Uzakta",
    4: "Ertele",
    5: "Takas yapmak istiyor",
    6: "Oynamak istiyor",
}


class SteamApiError(RuntimeError):
    def __init__(self, message: str, *, status_code: int = 502) -> None:
        super().__init__(message)
        self.status_code = status_code


class SteamApiClient:
    def __init__(self, api_key: str, *, cache_seconds: int = 180) -> None:
        if not api_key.strip():
            raise ValueError("Steam Web API key is empty")
        self.api_key = api_key.strip()
        self.cache_seconds = cache_seconds
        self.session = requests.Session()
        self.session.headers.update({"user-agent": "ParziSteamTools/1.0"})
        self._cache: dict[str, tuple[float, Any]] = {}
        self._cache_lock = threading.Lock()

    def _cached(self, key: str, loader: Callable[[], Any]) -> Any:
        now = time.monotonic()
        with self._cache_lock:
            cached = self._cache.get(key)
            if cached and cached[0] > now:
                return cached[1]
        value = loader()
        with self._cache_lock:
            self._cache[key] = (now + self.cache_seconds, value)
        return value

    def _get(self, path: str, params: dict[str, object]) -> dict[str, Any]:
        try:
            response = self.session.get(
                f"https://api.steampowered.com/{path.lstrip('/')}",
                params={**params, "key": self.api_key, "format": "json"},
                timeout=10,
            )
            if response.status_code == 401:
                raise SteamApiError("Steam Web API anahtarı reddedildi", status_code=503)
            if response.status_code == 429:
                raise SteamApiError(
                    "Steam sorgu sınırına ulaşıldı; biraz sonra tekrar dene",
                    status_code=429,
                )
            if response.status_code >= 500:
                raise SteamApiError("Steam servisi geçici olarak yanıt vermiyor")
            if response.status_code >= 400:
                raise SteamApiError("Steam sorguyu kabul etmedi")
            payload = response.json()
            if not isinstance(payload, dict):
                raise ValueError
            return payload
        except SteamApiError:
            raise
        except (requests.RequestException, TypeError, ValueError) as error:
            raise SteamApiError("Steam API bağlantısı kurulamadı") from error

    def _resolve_vanity(self, vanity: str) -> SteamIdentity:
        def load() -> SteamIdentity:
            payload = self._get(
                "ISteamUser/ResolveVanityURL/v1/",
                {"vanityurl": vanity, "url_type": 1},
            )
            response = payload.get("response", {})
            if not isinstance(response, dict) or response.get("success") != 1:
                raise SteamApiError("Steam özel profil adresi bulunamadı", status_code=404)
            try:
                parsed = parse_steam_input(str(response["steamid"]))
            except (KeyError, SteamIdentityError) as error:
                raise SteamApiError("Steam geçersiz bir profil ID'si döndürdü") from error
            return parsed.value  # type: ignore[return-value]

        return self._cached(f"vanity:{vanity.lower()}", load)

    def resolve_identity(self, raw_value: str) -> SteamIdentity:
        parsed: ParsedSteamInput = parse_steam_input(raw_value)
        if parsed.kind == "identity":
            return parsed.value  # type: ignore[return-value]
        return self._resolve_vanity(str(parsed.value))

    def _player_summary(self, identity: SteamIdentity) -> dict[str, Any]:
        payload = self._get(
            "ISteamUser/GetPlayerSummaries/v2/",
            {"steamids": str(identity.steam_id64)},
        )
        response = payload.get("response", {})
        players = response.get("players", []) if isinstance(response, dict) else []
        if not isinstance(players, list) or not players:
            raise SteamApiError("Steam profili bulunamadı", status_code=404)
        player = players[0]
        if not isinstance(player, dict):
            raise SteamApiError("Steam profili okunamadı")
        return player

    def _player_bans(self, identity: SteamIdentity) -> dict[str, Any]:
        payload = self._get(
            "ISteamUser/GetPlayerBans/v1/",
            {"steamids": str(identity.steam_id64)},
        )
        players = payload.get("players", [])
        if not isinstance(players, list) or not players or not isinstance(players[0], dict):
            return {}
        return players[0]

    @staticmethod
    def _timestamp(value: object) -> str | None:
        try:
            timestamp = int(value)
        except (TypeError, ValueError):
            return None
        if timestamp <= 0:
            return None
        return datetime.fromtimestamp(timestamp, timezone.utc).isoformat()

    def profile(self, raw_value: str) -> dict[str, Any]:
        identity = self.resolve_identity(raw_value)

        def load() -> dict[str, Any]:
            player = self._player_summary(identity)
            bans = self._player_bans(identity)
            visibility = int(player.get("communityvisibilitystate", 1))
            return {
                "ids": identity.as_dict(),
                "profile": {
                    "name": str(player.get("personaname") or "Bilinmeyen oyuncu"),
                    "real_name": player.get("realname"),
                    "profile_url": str(
                        player.get("profileurl") or identity.profile_permalink
                    ),
                    "avatar": player.get("avatarfull") or player.get("avatarmedium"),
                    "country_code": player.get("loccountrycode"),
                    "visibility": visibility,
                    "visibility_label": "Herkese açık" if visibility == 3 else "Gizli",
                    "persona_state": int(player.get("personastate", 0)),
                    "persona_state_label": PERSONA_STATES.get(
                        int(player.get("personastate", 0)), "Bilinmiyor"
                    ),
                    "game_name": player.get("gameextrainfo"),
                    "game_id": player.get("gameid"),
                    "created_at": self._timestamp(player.get("timecreated")),
                    "last_logoff": self._timestamp(player.get("lastlogoff")),
                },
                "bans": {
                    "vac_banned": bool(bans.get("VACBanned", False)),
                    "vac_ban_count": int(bans.get("NumberOfVACBans", 0)),
                    "game_ban_count": int(bans.get("NumberOfGameBans", 0)),
                    "community_banned": bool(bans.get("CommunityBanned", False)),
                    "economy_ban": str(bans.get("EconomyBan", "none")),
                },
            }

        return self._cached(f"profile:{identity.steam_id64}", load)

    def owned_games(self, steam_id64: str) -> dict[str, Any]:
        identity = self.resolve_identity(steam_id64)

        def load() -> dict[str, Any]:
            payload = self._get(
                "IPlayerService/GetOwnedGames/v1/",
                {
                    "steamid": str(identity.steam_id64),
                    "include_appinfo": 1,
                    "include_played_free_games": 1,
                },
            )
            response = payload.get("response", {})
            if not isinstance(response, dict) or "game_count" not in response:
                return {
                    "visible": False,
                    "game_count": None,
                    "games": [],
                    "message": (
                        "Oyun ayrıntıları gizli. Steam ile giriş yapmak kimliği "
                        "doğrular ancak Steam gizlilik ayarlarını aşmaz."
                    ),
                }

            raw_games = response.get("games", [])
            games: list[dict[str, Any]] = []
            if isinstance(raw_games, list):
                for entry in raw_games:
                    if not isinstance(entry, dict):
                        continue
                    try:
                        app_id = int(entry["appid"])
                    except (KeyError, TypeError, ValueError):
                        continue
                    icon_hash = str(entry.get("img_icon_url") or "")
                    games.append(
                        {
                            "app_id": app_id,
                            "name": str(entry.get("name") or f"Steam App {app_id}"),
                            "playtime_minutes": int(entry.get("playtime_forever", 0)),
                            "recent_minutes": int(entry.get("playtime_2weeks", 0)),
                            "icon": (
                                "https://cdn.cloudflare.steamstatic.com/"
                                f"steamcommunity/public/images/apps/{app_id}/{icon_hash}.jpg"
                                if icon_hash
                                else None
                            ),
                            "store_url": f"https://store.steampowered.com/app/{app_id}/",
                        }
                    )
            games.sort(key=lambda item: item["playtime_minutes"], reverse=True)
            return {
                "visible": True,
                "game_count": int(response.get("game_count", len(games))),
                "games": games,
                "message": None,
            }

        return self._cached(f"games:{identity.steam_id64}", load)
