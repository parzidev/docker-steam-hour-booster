from __future__ import annotations

import base64
import json
import time
from dataclasses import dataclass
from typing import Callable

import requests
from Cryptodome.Cipher import PKCS1_v1_5
from Cryptodome.PublicKey import RSA
from google.protobuf.message import Message
from steam.protobufs.steammessages_auth_pb2 import (
    CAuthentication_BeginAuthSessionViaCredentials_Request,
    CAuthentication_BeginAuthSessionViaCredentials_Response,
    CAuthentication_GetPasswordRSAPublicKey_Request,
    CAuthentication_GetPasswordRSAPublicKey_Response,
    CAuthentication_PollAuthSessionStatus_Request,
    CAuthentication_PollAuthSessionStatus_Response,
    CAuthentication_UpdateAuthSessionWithSteamGuardCode_Request,
    CAuthentication_UpdateAuthSessionWithSteamGuardCode_Response,
    k_EAuthSessionGuardType_DeviceCode,
    k_EAuthSessionGuardType_DeviceConfirmation,
    k_EAuthSessionGuardType_EmailCode,
    k_EAuthSessionGuardType_None,
    k_EAuthTokenPlatformType_SteamClient,
)


AUTH_API_BASE = "https://api.steampowered.com/IAuthenticationService"


class SteamAuthenticationError(RuntimeError):
    def __init__(self, message: str, eresult: int | None = None) -> None:
        super().__init__(message)
        self.eresult = eresult


@dataclass(frozen=True)
class AuthenticationResult:
    refresh_token: str
    machine_token: str | None


def normalize_guard_code(code: str) -> str:
    return code.strip().upper()


def decode_jwt_payload(token: str) -> dict[str, object]:
    parts = token.split(".")
    if len(parts) != 3:
        raise ValueError("Steam token is not a JWT")
    padding = "=" * (-len(parts[1]) % 4)
    payload = base64.urlsafe_b64decode(parts[1] + padding)
    decoded = json.loads(payload.decode("utf-8"))
    if not isinstance(decoded, dict):
        raise ValueError("Steam token payload is invalid")
    return decoded


def validate_client_refresh_token(token: str) -> dict[str, object]:
    payload = decode_jwt_payload(token)
    audience = payload.get("aud", [])
    if isinstance(audience, str):
        audience = [audience]
    if payload.get("iss") != "steam" or "client" not in audience or "derive" not in audience:
        raise ValueError("Steam token is not a client refresh token")
    if int(payload.get("exp", 0)) <= int(time.time()) + 60:
        raise ValueError("Steam refresh token has expired")
    if not str(payload.get("sub", "")).isdecimal():
        raise ValueError("Steam refresh token has no valid SteamID")
    return payload


class SteamAuthenticator:
    def __init__(self, timeout: float = 20.0) -> None:
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update(
            {
                "accept": "application/json, text/plain, */*",
                "origin": "https://steamloopback.host",
                "referer": "https://steamloopback.host/",
                "user-agent": "Valve/Steam HTTP Client 1.0",
            }
        )

    def _call(
        self,
        method: str,
        request_message: Message,
        response_type: type[Message],
        *,
        use_get: bool = False,
    ) -> Message:
        encoded_request = base64.b64encode(request_message.SerializeToString()).decode("ascii")
        url = f"{AUTH_API_BASE}/{method}/v1/"
        if use_get:
            response = self.session.get(
                url,
                params={"input_protobuf_encoded": encoded_request},
                timeout=self.timeout,
            )
        else:
            response = self.session.post(
                url,
                files={"input_protobuf_encoded": (None, encoded_request)},
                timeout=self.timeout,
            )

        try:
            eresult = int(response.headers.get("x-eresult", "1"))
        except ValueError:
            eresult = None
        error_message = response.headers.get("x-error_message")
        if not 200 <= response.status_code < 300 or eresult not in (None, 1):
            message = error_message or f"Steam authentication failed (EResult {eresult})"
            raise SteamAuthenticationError(message, eresult)

        parsed_response = response_type()
        try:
            parsed_response.ParseFromString(response.content)
        except Exception as error:
            raise SteamAuthenticationError("Steam returned an invalid authentication response") from error
        return parsed_response

    def _encrypt_password(self, username: str, password: str) -> tuple[str, int]:
        rsa_response = self._call(
            "GetPasswordRSAPublicKey",
            CAuthentication_GetPasswordRSAPublicKey_Request(account_name=username),
            CAuthentication_GetPasswordRSAPublicKey_Response,
            use_get=True,
        )
        public_key = RSA.construct(
            (int(rsa_response.publickey_mod, 16), int(rsa_response.publickey_exp, 16))
        )
        encrypted = PKCS1_v1_5.new(public_key).encrypt(password.encode("utf-8"))
        return base64.b64encode(encrypted).decode("ascii"), int(rsa_response.timestamp)

    def authenticate(
        self,
        username: str,
        password: str,
        machine_token: str | None = None,
        *,
        code_prompt: Callable[[str], str] = input,
        status_callback: Callable[[str, str], None] | None = None,
        login_timeout: float = 300.0,
    ) -> AuthenticationResult:
        encrypted_password, key_timestamp = self._encrypt_password(username, password)
        begin_request = CAuthentication_BeginAuthSessionViaCredentials_Request(
            account_name=username,
            encrypted_password=encrypted_password,
            encryption_timestamp=key_timestamp,
            remember_login=True,
            platform_type=k_EAuthTokenPlatformType_SteamClient,
            persistence=1,
            website_id="Unknown",
        )
        begin_request.device_details.device_friendly_name = "DESKTOP-STEAMHOUR"
        begin_request.device_details.platform_type = k_EAuthTokenPlatformType_SteamClient
        begin_request.device_details.os_type = 16
        begin_request.device_details.gaming_device_type = 1
        if machine_token:
            begin_request.guard_data = machine_token

        begin_response = self._call(
            "BeginAuthSessionViaCredentials",
            begin_request,
            CAuthentication_BeginAuthSessionViaCredentials_Response,
        )
        if not begin_response.client_id or not begin_response.request_id or not begin_response.steamid:
            raise SteamAuthenticationError("Steam did not create an authentication session")

        allowed_types = {
            confirmation.confirmation_type
            for confirmation in begin_response.allowed_confirmations
        }
        if k_EAuthSessionGuardType_DeviceCode in allowed_types:
            guard_type = k_EAuthSessionGuardType_DeviceCode
            guard_method = "mobile 2FA"
        elif k_EAuthSessionGuardType_EmailCode in allowed_types:
            guard_type = k_EAuthSessionGuardType_EmailCode
            guard_method = "email"
        else:
            guard_type = None
            guard_method = "mobile approval"

        if guard_type is not None:
            if status_callback:
                status_callback("waiting_for_steam_guard", guard_method)
            for attempt in range(3):
                code = normalize_guard_code(code_prompt("Steam Guard kodu: "))
                if not code:
                    raise SteamAuthenticationError("Steam Guard code cannot be empty")
                try:
                    self._call(
                        "UpdateAuthSessionWithSteamGuardCode",
                        CAuthentication_UpdateAuthSessionWithSteamGuardCode_Request(
                            client_id=begin_response.client_id,
                            steamid=begin_response.steamid,
                            code=code,
                            code_type=guard_type,
                        ),
                        CAuthentication_UpdateAuthSessionWithSteamGuardCode_Response,
                    )
                    break
                except SteamAuthenticationError:
                    if attempt == 2:
                        raise
                    if status_callback:
                        status_callback("waiting_for_steam_guard", f"incorrect {guard_method} code")
        elif k_EAuthSessionGuardType_DeviceConfirmation in allowed_types:
            if status_callback:
                status_callback("waiting_for_mobile_approval", guard_method)
        elif allowed_types and k_EAuthSessionGuardType_None not in allowed_types:
            raise SteamAuthenticationError(
                f"Unsupported Steam Guard confirmation types: {sorted(allowed_types)}"
            )

        deadline = time.monotonic() + login_timeout
        poll_interval = min(10.0, max(1.0, float(begin_response.interval or 2.0)))
        latest_machine_token = machine_token
        while time.monotonic() < deadline:
            poll_response = self._call(
                "PollAuthSessionStatus",
                CAuthentication_PollAuthSessionStatus_Request(
                    client_id=begin_response.client_id,
                    request_id=begin_response.request_id,
                ),
                CAuthentication_PollAuthSessionStatus_Response,
            )
            if poll_response.new_guard_data:
                latest_machine_token = poll_response.new_guard_data
            if poll_response.refresh_token:
                validate_client_refresh_token(poll_response.refresh_token)
                return AuthenticationResult(
                    refresh_token=poll_response.refresh_token,
                    machine_token=latest_machine_token,
                )
            time.sleep(poll_interval)

        raise SteamAuthenticationError("Steam Guard authentication timed out")
