from __future__ import annotations

from steam.client import SteamClient
from steam.core.msg import MsgProto
from steam.enums import EOSType, EResult
from steam.enums.emsg import EMsg
from steam.steamid import SteamID
from steam.utils import ip4_to_int

from .auth import validate_client_refresh_token


class ModernSteamClient(SteamClient):
    """ValvePython client with current refresh-token logon support."""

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
