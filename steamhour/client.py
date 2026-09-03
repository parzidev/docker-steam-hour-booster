from __future__ import annotations

from steam.client import SteamClient
from steam.core.cm import CMClient
from steam.core.connection import TCPConnection
from steam.core.msg import MsgProto
from steam.enums import EOSType, EResult
from steam.enums.emsg import EMsg
from steam.steamid import SteamID
from steam.utils import ip4_to_int

from .auth import validate_client_refresh_token


class TimedTCPConnection(TCPConnection):
    """Steam TCP transport with a finite per-server connection timeout."""

    def __init__(self, connect_timeout_seconds: float) -> None:
        super().__init__()
        self.connect_timeout_seconds = connect_timeout_seconds

    def _new_socket(self) -> None:
        super()._new_socket()
        self.socket.settimeout(self.connect_timeout_seconds)

    def connect(self, server_addr: tuple[str, int]) -> bool:
        connected = super().connect(server_addr)
        if connected:
            # The timeout is only for the TCP handshake. Steam's reader loop is
            # intentionally long-lived and must not time out while idle.
            self.socket.settimeout(None)
        return connected


class ModernSteamClient(SteamClient):
    """ValvePython client with current refresh-token logon support."""

    def __init__(
        self,
        *,
        cm_connect_timeout_seconds: float = 8.0,
        cm_connect_attempts: int = 4,
    ) -> None:
        super().__init__()
        if cm_connect_timeout_seconds <= 0:
            raise ValueError("CM connection timeout must be positive")
        if cm_connect_attempts < 1:
            raise ValueError("CM connection attempts must be positive")
        self.connection = TimedTCPConnection(cm_connect_timeout_seconds)
        self.cm_connect_attempts = cm_connect_attempts
        self.last_logoff_result: EResult | None = None

    def connect(self, retry: int = 0, delay: int = 0) -> bool:
        # ValvePython otherwise reloads a persisted, possibly bad CM list and
        # retries it forever. Bypass that cache and bound each fresh discovery
        # cycle so the service can ask Steam's WebAPI again on the next retry.
        attempts = retry or self.cm_connect_attempts
        return bool(CMClient.connect(self, retry=attempts, delay=delay))

    def login_with_refresh_token(self, refresh_token: str) -> EResult:
        token_payload = validate_client_refresh_token(refresh_token)
        pre_login_result = self._pre_login()
        if pre_login_result != EResult.OK:
            return pre_login_result

        steam_id = SteamID(int(str(token_payload["sub"])))
        message = MsgProto(EMsg.ClientLogon)
        message.header.steamid = steam_id
        message.body.protocol_version = 65580
        message.body.client_package_version = 1561159470
        message.body.client_os_type = EOSType.Windows10
        message.body.client_language = "english"
        message.body.should_remember_password = True
        message.body.supports_rate_limit_response = True
        message.body.chat_mode = self.chat_mode
        message.body.machine_name = "DESKTOP-STEAMHOUR"
        message.body.obfuscated_private_ip.v4 = (
            ip4_to_int(self.connection.local_address) ^ 0xF00DBAAD
        )
        message.body.access_token = refresh_token

        self.username = str(token_payload.get("sub", ""))
        self.send(message)
        response = self.wait_msg(EMsg.ClientLogOnResponse, timeout=30)
        if response and response.body.eresult == EResult.OK:
            self.sleep(0.5)
        return EResult(response.body.eresult) if response else EResult.Fail

    def get_user_stats(self, app_id: int, *, timeout: float = 20.0):
        message = MsgProto(EMsg.ClientGetUserStats)
        message.body.game_id = app_id
        self.send(message)
        response = self.wait_msg(EMsg.ClientGetUserStatsResponse, timeout=timeout)
        if response is None:
            raise RuntimeError("Steam achievement data timed out")
        result = EResult(response.body.eresult)
        if result != EResult.OK:
            raise RuntimeError(f"Steam rejected achievement data request: {result!r}")
        return response.body
