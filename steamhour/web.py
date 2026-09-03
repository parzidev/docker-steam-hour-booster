from __future__ import annotations

import asyncio
import html
import logging
import os
import re
import threading
from collections import deque
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response, status
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .app import parse_app_ids
from .control import SteamServiceController
from .security import BearerTokenAuth, DashboardAuth, LoginRateLimiter


SESSION_COOKIE = "steamhour_session"
PACKAGE_DIRECTORY = Path(__file__).resolve().parent
WEB_DIRECTORY = PACKAGE_DIRECTORY / "web_assets"
LOG = logging.getLogger("steamhour.web")


def normalize_web_root_path(raw_value: str) -> str:
    value = raw_value.strip()
    if value in {"", "/"}:
        return ""
    value = value.rstrip("/")
    if not re.fullmatch(r"(?:/[A-Za-z0-9._~-]+)+", value):
        raise ValueError("WEB_ROOT_PATH must be empty or an absolute URL path")
    if any(segment in {".", ".."} for segment in value.split("/")):
        raise ValueError("WEB_ROOT_PATH cannot contain dot segments")
    return value


WEB_ROOT_PATH = normalize_web_root_path(os.getenv("WEB_ROOT_PATH", ""))
SESSION_COOKIE_PATH = WEB_ROOT_PATH or "/"


def public_path(path: str) -> str:
    if not path.startswith("/"):
        raise ValueError("Public paths must start with /")
    return f"{WEB_ROOT_PATH}{path}"


class RingLogHandler(logging.Handler):
    def __init__(self, capacity: int = 300) -> None:
        super().__init__()
        self._entries: deque[str] = deque(maxlen=capacity)
        self._lock = threading.Lock()
        self.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))

    def emit(self, record: logging.LogRecord) -> None:
        try:
            rendered = self.format(record)
        except Exception:
            return
        with self._lock:
            self._entries.append(rendered)

    def entries(self, limit: int = 120) -> list[str]:
        with self._lock:
            return list(self._entries)[-limit:]


RING_LOGS = RingLogHandler()


def configure_logging() -> None:
    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", "INFO").upper(),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    root_logger = logging.getLogger()
    if RING_LOGS not in root_logger.handlers:
        root_logger.addHandler(RING_LOGS)
    logging.getLogger("steam").setLevel(logging.WARNING)
    logging.getLogger("CMClient").setLevel(logging.WARNING)
    logging.getLogger("SteamClient").setLevel(logging.WARNING)


class Runtime:
    def __init__(self) -> None:
        username = os.environ.get("STEAM_USERNAME", "").strip()
        if not username:
            raise RuntimeError("STEAM_USERNAME is required")
        fallback_app_ids = parse_app_ids(os.environ.get("STEAM_APP_IDS", ""))
        state_directory = Path(os.getenv("STEAM_STATE_DIR", "/state"))
        state_directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.controller = SteamServiceController(
            username=username,
            fallback_app_ids=fallback_app_ids,
            password_file=Path(
                os.getenv("STEAM_PASSWORD_FILE", "/run/secrets/steam_password")
            ),
            state_directory=state_directory,
        )
        self.auth = DashboardAuth(
            username=os.getenv("WEB_USERNAME", "admin").strip() or "admin",
            password_file=Path(
                os.getenv("WEB_PASSWORD_FILE", "/run/secrets/dashboard_password")
            ),
            state_directory=state_directory,
        )
        self.login_limiter = LoginRateLimiter()
        self.remote_auth = BearerTokenAuth(
            Path(
                os.getenv(
                    "REMOTE_API_TOKEN_FILE",
                    "/run/secrets/remote_api_token",
                )
            )
        )
        self.cookie_secure = os.getenv("WEB_COOKIE_SECURE", "false").lower() in {
            "1",
            "true",
            "yes",
        }
        self.autostart = os.getenv("STEAM_AUTOSTART", "true").lower() not in {
            "0",
            "false",
            "no",
        }


async def run_worker_watchdog(runtime: Runtime) -> None:
    interval = max(10.0, float(os.getenv("STEAM_WATCHDOG_INTERVAL", "30")))
    while True:
        await asyncio.sleep(interval)
        try:
            action = await asyncio.to_thread(runtime.controller.watchdog_check)
            if action:
                LOG.info("Steam worker watchdog recovery completed: %s", action)
        except RuntimeError:
            # A Python thread cannot be killed safely. Exiting lets Docker's
            # unless-stopped policy replace the whole process if it ever wedges
            # beyond the bounded network timeouts.
            LOG.critical(
                "Steam worker watchdog could not recover cleanly; restarting container",
                exc_info=True,
            )
            os._exit(1)


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    runtime = Runtime()
    app.state.runtime = runtime
    if runtime.autostart:
        await asyncio.to_thread(runtime.controller.start)
    watchdog_task = asyncio.create_task(run_worker_watchdog(runtime))
    LOG.info("Dashboard started")
    try:
        yield
    finally:
        watchdog_task.cancel()
        with suppress(asyncio.CancelledError):
            await watchdog_task
        try:
            await asyncio.to_thread(runtime.controller.stop)
        except RuntimeError:
            LOG.exception("Steam worker did not stop cleanly during dashboard shutdown")
        LOG.info("Dashboard stopped")


app = FastAPI(
    title="Docker Steam Hour Booster",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
    lifespan=lifespan,
)
app.mount("/static", StaticFiles(directory=WEB_DIRECTORY), name="static")


class LoginPayload(BaseModel):
    username: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=1, max_length=512)


class GuardPayload(BaseModel):
    code: str = Field(min_length=1, max_length=20)


class AppsPayload(BaseModel):
    app_ids: list[int] = Field(min_length=1, max_length=32)


class RemoteAppPayload(BaseModel):
    app_id: int = Field(ge=1, le=0xFFFFFFFF)



def get_runtime(request: Request) -> Runtime:
    return request.app.state.runtime


def require_session(request: Request) -> str:
    runtime = get_runtime(request)
    token = request.cookies.get(SESSION_COOKIE)
    if not runtime.auth.verify_session(token):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Login required")
    return str(token)


def require_csrf(
    request: Request,
    session_token: str = Depends(require_session),
    x_csrf_token: str | None = Header(default=None),
) -> str:
    runtime = get_runtime(request)
    if not runtime.auth.verify_csrf(session_token, x_csrf_token):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid CSRF token")
    return session_token


def require_remote_token(
    request: Request,
    authorization: str | None = Header(default=None),
) -> str:
    if not get_runtime(request).remote_auth.verify(authorization):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Valid Bearer token required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return str(authorization)


def read_asset(name: str) -> str:
    return (WEB_DIRECTORY / name).read_text(encoding="utf-8").replace(
        "__BASE_PATH__", html.escape(WEB_ROOT_PATH, quote=True)
    )


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' https: data:; "
        "style-src 'self'; script-src 'self'; connect-src 'self'; "
        "frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
    )
    if not request.url.path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/healthz")
def healthz(request: Request) -> dict[str, Any]:
    runtime = get_runtime(request)
    snapshot = runtime.controller.snapshot()
    worker_ok = (
        not snapshot["desired_running"]
        or (snapshot["worker_alive"] and not snapshot["worker_stale"])
    )
    return {
        "ok": worker_ok,
        "worker_alive": snapshot["worker_alive"],
        "worker_stale": snapshot["worker_stale"],
        "worker_state": snapshot["worker"].get("state", "unknown"),
    }


@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    runtime = get_runtime(request)
    if runtime.auth.verify_session(request.cookies.get(SESSION_COOKIE)):
        return RedirectResponse(public_path("/"), status_code=status.HTTP_303_SEE_OTHER)
    return HTMLResponse(read_asset("login.html"))


@app.post("/api/login")
def login(request: Request, payload: LoginPayload):
    runtime = get_runtime(request)
    identity = request.client.host if request.client else "unknown"
    if not runtime.login_limiter.allowed(identity):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many login attempts; wait five minutes",
        )
    if not runtime.auth.verify_credentials(payload.username, payload.password):
        runtime.login_limiter.record_failure(identity)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid login")
    runtime.login_limiter.clear(identity)
    token = runtime.auth.issue_session()
    response = JSONResponse({"ok": True})
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=runtime.auth.session_seconds,
        httponly=True,
        secure=runtime.cookie_secure,
        samesite="strict",
        path=SESSION_COOKIE_PATH,
    )
    return response


@app.get("/", response_class=HTMLResponse)
def dashboard(request: Request):
    runtime = get_runtime(request)
    token = request.cookies.get(SESSION_COOKIE)
    if not runtime.auth.verify_session(token):
        return RedirectResponse(
            public_path("/login"), status_code=status.HTTP_303_SEE_OTHER
        )
    csrf_token = runtime.auth.csrf_token(str(token))
    content = read_asset("dashboard.html").replace(
        "__CSRF_TOKEN__", html.escape(csrf_token, quote=True)
    )
    return HTMLResponse(content)


@app.post("/api/logout")
def logout(_session: str = Depends(require_csrf)):
    response = JSONResponse({"ok": True})
    response.delete_cookie(SESSION_COOKIE, path=SESSION_COOKIE_PATH)
    return response


@app.get("/api/status")
async def api_status(
    request: Request,
    _session: str = Depends(require_session),
) -> dict[str, Any]:
    runtime = get_runtime(request)
    snapshot, apps = await asyncio.gather(
        asyncio.to_thread(runtime.controller.snapshot),
        asyncio.to_thread(runtime.controller.app_catalog),
    )
    snapshot["apps"] = apps
    snapshot["logs"] = RING_LOGS.entries()
    return snapshot


def remote_status_payload(
    snapshot: dict[str, Any],
    *,
    action: str | None = None,
    changed: bool | None = None,
) -> dict[str, Any]:
    worker = snapshot.get("worker", {})
    if not isinstance(worker, dict):
        worker = {}
    state_name = str(worker.get("state", "unknown"))
    desired_running = bool(snapshot.get("desired_running"))
    worker_alive = bool(snapshot.get("worker_alive"))
    worker_stale = bool(snapshot.get("worker_stale"))
    payload: dict[str, Any] = {
        "ok": (not desired_running and not worker_alive)
        or (desired_running and worker_alive and not worker_stale),
        "service": "steamhour",
        "state": state_name,
        "idling": state_name == "running" and worker_alive and not worker_stale,
        "desired_running": desired_running,
        "worker_alive": worker_alive,
        "worker_stale": worker_stale,
        "app_ids": list(snapshot.get("app_ids", [])),
        "uptime_seconds": int(snapshot.get("uptime_seconds", 0) or 0),
        "status_age_seconds": snapshot.get("worker_status_age_seconds"),
        "updated_at": worker.get("updated_at"),
        "retry_in_seconds": worker.get("retry_in_seconds"),
        "requires_guard": state_name
        in {"waiting_for_steam_guard", "waiting_for_mobile_approval"},
    }
    if action is not None:
        payload["action"] = action
    if changed is not None:
        payload["changed"] = changed
    return payload


def updated_remote_app_ids(
    current_app_ids: list[int],
    operation: str,
    app_id: int,
) -> tuple[list[int], bool]:
    if operation == "add":
        if app_id in current_app_ids:
            return list(current_app_ids), False
        if len(current_app_ids) >= 32:
            raise ValueError("A maximum of 32 AppIDs is supported per account")
        return [*current_app_ids, app_id], True
    if operation == "remove":
        if app_id not in current_app_ids:
            return list(current_app_ids), False
        if len(current_app_ids) == 1:
            raise ValueError("At least one AppID must remain configured")
        return [value for value in current_app_ids if value != app_id], True
    raise ValueError("Unknown app operation")


@app.get("/api/remote/status")
async def remote_api_status(
    request: Request,
    _token: str = Depends(require_remote_token),
) -> dict[str, Any]:
    snapshot = await asyncio.to_thread(get_runtime(request).controller.snapshot)
    return remote_status_payload(snapshot)


@app.put("/api/remote/apps")
async def remote_replace_apps(
    payload: AppsPayload,
    request: Request,
    _token: str = Depends(require_remote_token),
) -> dict[str, Any]:
    runtime = get_runtime(request)
    try:
        normalized_app_ids = list(
            parse_app_ids(",".join(str(value) for value in payload.app_ids))
        )
        current_snapshot = await asyncio.to_thread(runtime.controller.snapshot)
        current_app_ids = list(current_snapshot.get("app_ids", []))
        changed = normalized_app_ids != current_app_ids
        if changed:
            await asyncio.to_thread(
                runtime.controller.set_app_ids,
                normalized_app_ids,
            )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except RuntimeError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    LOG.info("Remote API replaced Steam worker AppIDs")
    snapshot = await asyncio.to_thread(runtime.controller.snapshot)
    return remote_status_payload(snapshot, action="replace_apps", changed=changed)


@app.post("/api/remote/apps/{operation}")
async def remote_update_app(
    operation: str,
    payload: RemoteAppPayload,
    request: Request,
    _token: str = Depends(require_remote_token),
) -> dict[str, Any]:
    if operation not in {"add", "remove"}:
        raise HTTPException(status_code=404, detail="Unknown app operation")
    runtime = get_runtime(request)
    try:
        current_snapshot = await asyncio.to_thread(runtime.controller.snapshot)
        current_app_ids = list(current_snapshot.get("app_ids", []))
        app_ids, changed = updated_remote_app_ids(
            current_app_ids,
            operation,
            payload.app_id,
        )
        if changed:
            await asyncio.to_thread(runtime.controller.set_app_ids, app_ids)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except RuntimeError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    LOG.info(
        "Remote API requested AppID operation: %s %s",
        operation,
        payload.app_id,
    )
    snapshot = await asyncio.to_thread(runtime.controller.snapshot)
    return remote_status_payload(
        snapshot,
        action=f"{operation}_app",
        changed=changed,
    )


@app.post("/api/remote/{action}")
async def remote_service_action(
    action: str,
    request: Request,
    _token: str = Depends(require_remote_token),
) -> dict[str, Any]:
    if action not in {"start", "stop", "restart"}:
        raise HTTPException(status_code=404, detail="Unknown service action")
    runtime = get_runtime(request)
    try:
        if action == "start":
            changed = await asyncio.to_thread(runtime.controller.start)
        elif action == "stop":
            changed = await asyncio.to_thread(runtime.controller.stop)
        else:
            await asyncio.to_thread(runtime.controller.restart)
            changed = True
    except RuntimeError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    LOG.info("Remote API requested Steam worker action: %s", action)
    snapshot = await asyncio.to_thread(runtime.controller.snapshot)
    return remote_status_payload(snapshot, action=action, changed=changed)


@app.post("/api/guard")
def submit_guard(
    request: Request,
    payload: GuardPayload,
    _session: str = Depends(require_csrf),
) -> dict[str, bool]:
    runtime = get_runtime(request)
    try:
        runtime.controller.submit_guard_code(payload.code)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except RuntimeError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    return {"ok": True}


@app.put("/api/apps")
async def update_apps(
    request: Request,
    payload: AppsPayload,
    _session: str = Depends(require_csrf),
) -> dict[str, Any]:
    runtime = get_runtime(request)
    try:
        app_ids = await asyncio.to_thread(runtime.controller.set_app_ids, payload.app_ids)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except RuntimeError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    return {"ok": True, "app_ids": list(app_ids)}


@app.get("/api/achievements/{app_id}")
async def achievement_catalog(
    app_id: int,
    request: Request,
    _session: str = Depends(require_session),
) -> dict[str, Any]:
    if not 1 <= app_id <= 0xFFFFFFFF:
        raise HTTPException(status_code=400, detail="Invalid Steam AppID")
    try:
        return await asyncio.to_thread(
            get_runtime(request).controller.achievement_catalog,
            app_id,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except RuntimeError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error


@app.post("/api/achievements/catalog")
async def connect_and_get_achievement_catalog(
    payload: RemoteAppPayload,
    request: Request,
    _session: str = Depends(require_csrf),
) -> dict[str, Any]:
    try:
        return await asyncio.to_thread(
            get_runtime(request).controller.connect_and_get_achievement_catalog,
            payload.app_id,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except RuntimeError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error




@app.post("/api/service/{action}")
async def service_action(
    action: str,
    request: Request,
    _session: str = Depends(require_csrf),
) -> dict[str, Any]:
    runtime = get_runtime(request)
    try:
        if action == "start":
            changed = await asyncio.to_thread(runtime.controller.start)
        elif action == "stop":
            changed = await asyncio.to_thread(runtime.controller.stop)
        elif action == "restart":
            await asyncio.to_thread(runtime.controller.restart)
            changed = True
        else:
            raise HTTPException(status_code=404, detail="Unknown service action")
    except RuntimeError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    return {"ok": True, "changed": changed}


def main() -> None:
    uvicorn.run(
        app,
        host=os.getenv("WEB_HOST", "0.0.0.0"),
        port=int(os.getenv("WEB_INTERNAL_PORT", "8080")),
        proxy_headers=False,
        server_header=False,
        access_log=False,
    )


if __name__ == "__main__":
    main()
