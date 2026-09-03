from __future__ import annotations

import logging
import os
import re
import stat
import threading
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from ipaddress import ip_address
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import requests
import uvicorn
from fastapi import FastAPI, HTTPException, Query, Request, Response, status
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from .identity import SteamIdentityError, parse_canonical_steam_id64
from .session import SessionSigner, safe_return_path
from .steam_api import SteamApiClient, SteamApiError


LOG = logging.getLogger("steamsite")
PACKAGE_ROOT = Path(__file__).resolve().parent.parent
STATIC_ROOT = PACKAGE_ROOT / "static"
STEAM_OPENID_ENDPOINT = "https://steamcommunity.com/openid/login"
SESSION_COOKIE = "parzi_steam_session"
OPENID_STATE_COOKIE = "parzi_steam_openid_state"


def read_private_secret(path: Path) -> str:
    file_stat = path.stat()
    if stat.S_IMODE(file_stat.st_mode) & 0o077:
        raise PermissionError(f"Secret file {path} must have mode 0600")
    value = path.read_text(encoding="utf-8").strip()
    if not value:
        raise ValueError(f"Secret file {path} is empty")
    return value


class RequestRateLimiter:
    def __init__(self, limit: int = 60, window_seconds: int = 60) -> None:
        self.limit = limit
        self.window_seconds = window_seconds
        self._requests: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allowed(self, identity: str) -> bool:
        now = time.monotonic()
        with self._lock:
            entries = self._requests[identity]
            while entries and now - entries[0] > self.window_seconds:
                entries.popleft()
            if len(entries) >= self.limit:
                return False
            entries.append(now)
            return True


class Runtime:
    def __init__(self) -> None:
        site_base_url = os.getenv("SITE_BASE_URL", "https://steam.parzi.dev").rstrip("/")
        if not re.fullmatch(r"https://[A-Za-z0-9.-]+(?::[0-9]+)?", site_base_url):
            raise RuntimeError("SITE_BASE_URL must be an HTTPS origin")
        self.site_base_url = site_base_url
        self.cookie_secure = os.getenv("SITE_COOKIE_SECURE", "true").lower() not in {
            "0",
            "false",
            "no",
        }
        self.api = SteamApiClient(
            read_private_secret(
                Path(
                    os.getenv(
                        "STEAM_WEB_API_KEY_FILE",
                        "/run/secrets/steam_web_api_key",
                    )
                )
            )
        )
        state_directory = Path(os.getenv("SITE_STATE_DIR", "/state"))
        state_directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.signer = SessionSigner(state_directory / "session_key")
        self.rate_limiter = RequestRateLimiter()


@asynccontextmanager
async def lifespan(app: FastAPI):
    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", "INFO").upper(),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    app.state.runtime = Runtime()
    LOG.info("Steam tools portal started")
    yield
    LOG.info("Steam tools portal stopped")


app = FastAPI(
    title="Parzi Steam Tools",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
    lifespan=lifespan,
)
app.mount("/static", StaticFiles(directory=STATIC_ROOT), name="static")


def get_runtime(request: Request) -> Runtime:
    return request.app.state.runtime


def client_identity(request: Request) -> str:
    cloudflare_address = request.headers.get("cf-connecting-ip", "")
    forwarded = request.headers.get("x-forwarded-for", "")
    for candidate in (cloudflare_address, forwarded.split(",", 1)[0]):
        try:
            return str(ip_address(candidate.strip()))
        except ValueError:
            continue
    return request.client.host if request.client else "unknown"


def require_api_rate_limit(request: Request) -> None:
    if not get_runtime(request).rate_limiter.allowed(client_identity(request)):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Çok fazla sorgu gönderildi; bir dakika sonra tekrar dene",
        )


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' https: data:; "
        "style-src 'self'; script-src 'self'; connect-src 'self'; "
        "frame-ancestors 'none'; base-uri 'none'; form-action 'self' "
        "https://steamcommunity.com"
    )
    if request.url.path.startswith("/static/"):
        response.headers["Cache-Control"] = "public, max-age=3600"
    else:
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(SteamIdentityError)
def identity_error(_request: Request, error: SteamIdentityError):
    return JSONResponse({"detail": str(error)}, status_code=400)


@app.exception_handler(SteamApiError)
def api_error(_request: Request, error: SteamApiError):
    return JSONResponse({"detail": str(error)}, status_code=error.status_code)


@app.get("/healthz")
def healthz() -> dict[str, bool]:
    return {"ok": True}


@app.get("/")
def homepage():
    return FileResponse(STATIC_ROOT / "index.html")


def canonical_user_id(steam_id64: str) -> str:
    try:
        identity = parse_canonical_steam_id64(steam_id64)
    except SteamIdentityError as error:
        raise HTTPException(status_code=404, detail="Steam kullanıcısı bulunamadı") from error
    return str(identity.steam_id64)


def canonical_user_links(runtime: Runtime, steam_id64: str) -> dict[str, str]:
    base = runtime.site_base_url
    return {
        "profile": f"{base}/user/{steam_id64}",
        "games": f"{base}/user/{steam_id64}/games",
        "api_profile": f"{base}/api/user/{steam_id64}",
        "api_games": f"{base}/api/user/{steam_id64}/games",
    }


@app.get("/user/{steam_id64}")
@app.get("/user/{steam_id64}/games")
def canonical_user_page(steam_id64: str):
    canonical_user_id(steam_id64)
    return FileResponse(STATIC_ROOT / "user.html")


@app.get("/api/resolve")
def resolve_profile(
    request: Request,
    q: str = Query(min_length=1, max_length=200),
) -> dict[str, Any]:
    require_api_rate_limit(request)
    return get_runtime(request).api.profile(q)


@app.get("/api/user/{steam_id64}")
def canonical_user_profile(request: Request, steam_id64: str) -> dict[str, Any]:
    require_api_rate_limit(request)
    steam_id64 = canonical_user_id(steam_id64)
    runtime = get_runtime(request)
    return {
        **runtime.api.profile(steam_id64),
        "links": canonical_user_links(runtime, steam_id64),
    }


@app.get("/api/user/{steam_id64}/games")
@app.get("/api/profiles/{steam_id64}/games")
def profile_games(request: Request, steam_id64: str) -> dict[str, Any]:
    require_api_rate_limit(request)
    steam_id64 = canonical_user_id(steam_id64)
    runtime = get_runtime(request)
    return {
        **runtime.api.owned_games(steam_id64),
        "steam_id64": steam_id64,
        "links": canonical_user_links(runtime, steam_id64),
    }


def current_session(request: Request) -> dict[str, Any] | None:
    runtime = get_runtime(request)
    return runtime.signer.verify(request.cookies.get(SESSION_COOKIE), "steam_session")


@app.get("/api/me")
def current_user(request: Request) -> dict[str, Any]:
    session = current_session(request)
    if not session:
        return {"authenticated": False}
    steam_id64 = str(session.get("steam_id64", ""))
    try:
        profile = get_runtime(request).api.profile(steam_id64)
    except SteamApiError:
        try:
            identity = get_runtime(request).api.resolve_identity(steam_id64)
        except (SteamApiError, SteamIdentityError):
            return {"authenticated": False}
        profile = {"ids": identity.as_dict()}
    return {"authenticated": True, **profile}


@app.get("/auth/steam")
def steam_login(request: Request, return_to: str = "/"):
    runtime = get_runtime(request)
    destination = safe_return_path(return_to)
    state_token = runtime.signer.issue(
        "openid_state", {"return_to": destination}, ttl_seconds=600
    )
    callback = f"{runtime.site_base_url}/auth/steam/callback"
    return_url = f"{callback}?{urlencode({'state': state_token})}"
    parameters = {
        "openid.ns": "http://specs.openid.net/auth/2.0",
        "openid.mode": "checkid_setup",
        "openid.return_to": return_url,
        "openid.realm": f"{runtime.site_base_url}/",
        "openid.identity": "http://specs.openid.net/auth/2.0/identifier_select",
        "openid.claimed_id": "http://specs.openid.net/auth/2.0/identifier_select",
    }
    response = RedirectResponse(
        f"{STEAM_OPENID_ENDPOINT}?{urlencode(parameters)}",
        status_code=status.HTTP_303_SEE_OTHER,
    )
    response.set_cookie(
        OPENID_STATE_COOKIE,
        state_token,
        max_age=600,
        httponly=True,
        secure=runtime.cookie_secure,
        samesite="lax",
        path="/auth/steam/callback",
    )
    return response


@app.get("/auth/steam/callback")
def steam_callback(request: Request, state: str):
    runtime = get_runtime(request)
    cookie_state = request.cookies.get(OPENID_STATE_COOKIE)
    state_payload = runtime.signer.verify(state, "openid_state")
    if not state_payload or not cookie_state or not secrets_compare(state, cookie_state):
        raise HTTPException(status_code=400, detail="Steam giriş isteği geçersiz veya eskimiş")

    openid_values = {
        key: value
        for key, value in request.query_params.items()
        if key.startswith("openid.")
    }
    claimed_id = openid_values.get("openid.claimed_id", "")
    identity = openid_values.get("openid.identity", "")
    op_endpoint = openid_values.get("openid.op_endpoint", "").rstrip("/")
    return_to = openid_values.get("openid.return_to", "")
    expected_return_to = f"{runtime.site_base_url}/auth/steam/callback?{urlencode({'state': state})}"
    steam_id_match = re.fullmatch(
        r"https?://steamcommunity\.com/openid/id/([0-9]{17})", claimed_id
    )
    if (
        not steam_id_match
        or identity != claimed_id
        or op_endpoint != STEAM_OPENID_ENDPOINT.rstrip("/")
        or return_to != expected_return_to
    ):
        raise HTTPException(status_code=400, detail="Steam OpenID yanıtı doğrulanamadı")

    verification = {**openid_values, "openid.mode": "check_authentication"}
    try:
        steam_response = requests.post(
            STEAM_OPENID_ENDPOINT,
            data=verification,
            timeout=10,
            headers={"user-agent": "ParziSteamTools/1.0"},
        )
        valid = steam_response.status_code == 200 and "is_valid:true" in {
            line.strip() for line in steam_response.text.splitlines()
        }
    except requests.RequestException:
        valid = False
    if not valid:
        raise HTTPException(status_code=400, detail="Steam giriş doğrulaması başarısız")

    steam_id64 = steam_id_match.group(1)
    session_token = runtime.signer.issue(
        "steam_session", {"steam_id64": steam_id64}, ttl_seconds=43200
    )
    destination = safe_return_path(str(state_payload.get("return_to", "/")))
    separator = "&" if "?" in destination else "?"
    response = RedirectResponse(
        f"{destination}{separator}login=success",
        status_code=status.HTTP_303_SEE_OTHER,
    )
    response.delete_cookie(OPENID_STATE_COOKIE, path="/auth/steam/callback")
    response.set_cookie(
        SESSION_COOKIE,
        session_token,
        max_age=43200,
        httponly=True,
        secure=runtime.cookie_secure,
        samesite="lax",
        path="/",
    )
    return response


def secrets_compare(left: str, right: str) -> bool:
    import hmac

    return hmac.compare_digest(left, right)


@app.post("/auth/logout")
def steam_logout(request: Request):
    runtime = get_runtime(request)
    origin = request.headers.get("origin")
    if origin and origin.rstrip("/") != runtime.site_base_url:
        raise HTTPException(status_code=403, detail="Geçersiz istek kaynağı")
    response = JSONResponse({"ok": True})
    response.delete_cookie(SESSION_COOKIE, path="/")
    return response


def main() -> None:
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=int(os.getenv("SITE_INTERNAL_PORT", "8000")),
        proxy_headers=False,
        server_header=False,
        access_log=False,
    )


if __name__ == "__main__":
    main()
