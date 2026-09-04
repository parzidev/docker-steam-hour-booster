# Docker Steam Hour Booster

> Engineering README reviewed from the repository state on 2026-09-05. Observed facts are separated from items that still need manual verification.

**Repository:** [parzidev/docker-steam-hour-booster](https://github.com/parzidev/docker-steam-hour-booster)  
**Visibility:** public  
**Default branch:** `main`  
**Latest GitHub push observed:** `2026-09-03T23:31:25Z`  
**Scanned HEAD:** `aa0d37e6929412b5ac0de748abd388aafe7d1dca`  
**Repository description:** Headless Dockerized Python service for idling multiple Steam AppIDs with persistent Steam Guard authentication.

## Purpose and scope

A self-hosted Steam toolkit composed of a public profile portal and a private Docker dashboard. Resolve Steam identities, inspect public profiles and libraries, sign in with Steam OpenID, manage several idled AppIDs, monitor the Steam worker, and browse account achievements without modifying them.

The repository currently contains **46** source-tree files, including **26** code-like files. This README describes the repository as it exists in the scanned snapshot; it is not a claim that every historical or runtime path is still active.

## Capability inventory

### README evidence

The source README exposes these sections: `Steam Portal + Docker Hour Booster`, `What it includes`, `Architecture`, `Requirements`, `Recommended network setup`, `Quick start`, `Public portal deployment`, `Dashboard actions`, `Public portal`, `Remote control API`, `Configuration`, `Application environment (`config.env`)`, `Compose environment (`.env`)`, `Public portal environment`, `Operations`, `Persistent data and backup`, `Security model`, `Troubleshooting`, `Steam Guard is requested`, `The worker keeps reconnecting`, `Achievement data does not appear`, `Public login loops or fails`, `Games are hidden`, `Development`, `Repository layout`, `License`.

### Detected technology profile

| `Python` | 16 code-like files |
| `HTML` | 4 code-like files |
| `JavaScript` | 4 code-like files |
| `CSS` | 2 code-like files |

### Project structure

Top-level paths observed:

- `.dockerignore`
- `.env.example`
- `.gitignore`
- `Dockerfile`
- `LICENSE`
- `README.md`
- `backups`
- `compose.yaml`
- `config.env.example`
- `healthcheck.py`
- `requirements.txt`
- `site`
- `steamhour`
- `tests`

Key entrypoint candidates:

- `site/app/static/app.css`
- `site/app/static/app.js`
- `site/app/static/index.html`
- `site/app/steamsite/main.py`
- `steamhour/app.py`
- `steamhour/web_assets/app.css`
- `steamhour/web_assets/app.js`
- `tests/test_app.py`

## Architecture and runtime shape

| Area | Observed evidence |
| --- | --- |
| Containerization | Docker artifacts detected: `Dockerfile`, `backups/2026-07-30-remote-api/compose.yaml`, `compose.yaml`, `site/app/Dockerfile`, `site/backups/2026-07-30-homepage-live/compose.yaml`, `site/compose.yaml` |
| Compose services | `steam`, `steamhour`, `steamsite`, `steamsite-app` |
| Entrypoint candidates | `site/app/static/app.css`, `site/app/static/app.js`, `site/app/static/index.html`, `site/app/steamsite/main.py`, `steamhour/app.py`, `steamhour/web_assets/app.css`, `steamhour/web_assets/app.js`, `tests/test_app.py` |
| Build/config manifests | `Dockerfile`, `backups/2026-07-30-remote-api/compose.yaml`, `compose.yaml`, `requirements.txt`, `site/app/Dockerfile`, `site/app/requirements.txt`, `site/backups/2026-07-30-homepage-live/compose.yaml`, `site/compose.yaml` |

Interpretation boundary: filenames and manifests show where a component may start, but they do not prove deployment topology, request flow, persistence semantics, or production readiness. Those items should be confirmed against the implementation before making operational claims about the project.

## Code-level signals

The following patterns were extracted from readable code files. They are navigation aids for the next human review, not a substitute for reading the implementation:

**Integration/framework keywords:** `Cloudflare`, `FastAPI`, `Steam`

**Route-like declarations:**

- `@app.get("/healthz")`
- `@app.get("/")`
- `@app.get("/user/{steam_id64}")`
- `@app.get("/user/{steam_id64}/games")`
- `@app.get("/api/resolve")`
- `@app.get("/api/user/{steam_id64}")`
- `@app.get("/api/user/{steam_id64}/games")`
- `@app.get("/api/profiles/{steam_id64}/games")`
- `@app.get("/api/me")`
- `@app.get("/auth/steam")`
- `@app.get("/auth/steam/callback")`
- `@app.post("/auth/logout")`
- `@app.get("/login", response_class=HTMLResponse)`
- `@app.post("/api/login")`
- `@app.get("/", response_class=HTMLResponse)`
- `@app.post("/api/logout")`
- `@app.get("/api/status")`
- `@app.get("/api/remote/status")`
- `@app.put("/api/remote/apps")`
- `@app.post("/api/remote/apps/{operation}")`
- `@app.post("/api/remote/{action}")`
- `@app.post("/api/guard")`
- `@app.put("/api/apps")`
- `@app.get("/api/achievements/{app_id}")`
- `@app.post("/api/achievements/catalog")`
- `@app.post("/api/service/{action}")`

**Named functions/classes/types observed:** `api`, `notify`, `formatDate`, `formatPlaytime`, `setLoading`, `createBadge`, `renderProfile`, `renderIdentities`, `orderedGames`, `renderGames`, `loadGames`, `lookup`, `loadAccount`, `copyValue`, `configureRoutes`, `renderLibrary`, `SteamIdentityError`, `SteamIdentity`, `__post_init__`, `steam_id64`, `steam_id3`, `steam_id2`, `profile_permalink`, `as_dict`, `ParsedSteamInput`, `_identity_from_steam64`, `parse_canonical_steam_id64`, `parse_steam_input`, `read_private_secret`, `RequestRateLimiter`, `__init__`, `allowed`, `Runtime`, `lifespan`, `get_runtime`, `client_identity`, `require_api_rate_limit`, `security_headers`, `identity_error`, `api_error`, `healthz`, `homepage`, `canonical_user_id`, `canonical_user_links`, `canonical_user_page`, `resolve_profile`, `canonical_user_profile`, `profile_games`, `current_session`, `current_user`, `steam_login`, `steam_callback`, `secrets_compare`, `steam_logout`, `main`, `_encode`, `_decode`, `_atomic_private_write`, `SessionSigner`, `_load_or_create_key`

**Top-level import/module signals:** `__future__`, `json`, `os`, `urllib.request`, `re`, `dataclasses`, `urllib.parse`, `logging`, `stat`, `threading`, `time`, `collections`, `contextlib`, `ipaddress`, `pathlib`, `typing`, `requests`, `uvicorn`, `fastapi`, `fastapi.responses`, `fastapi.staticfiles`, `.identity`, `.session`, `.steam_api`, `hmac`, `base64`, `hashlib`, `secrets`, `tempfile`, `datetime`, `unittest`, `steamsite.identity`, `steamsite.session`, `queue`, `random`, `signal`, `gevent`, `vdf`, `steam.enums`, `steam.enums.emsg`, `.auth`, `.client`, `Cryptodome.Cipher`, `Cryptodome.PublicKey`, `google.protobuf.message`, `steam.protobufs.steammessages_auth_pb2`, `steam.client`, `steam.core.cm`, `steam.core.connection`, `steam.core.msg`, `steam.steamid`, `steam.utils`, `.app`, `asyncio`, `html`, `pydantic`, `.control`, `.security`, `types`, `unittest.mock`

## Setup and operation

The most relevant source README material is reproduced below:

## Recommended network setup

The dashboard intentionally uses plain HTTP so it can run without a domain or certificate. Bind it to a private Tailscale IP instead of exposing it to the public internet. Tailscale encrypts the connection between your devices.

Example private URL:

```text
http://100.x.y.z:8080
```

The default bind address is `127.0.0.1`, so the dashboard is not remotely reachable until you explicitly change it.

## Quick start

Clone the repository:

```sh
git clone https://github.com/parzidev/docker-steam-hour-booster.git
cd docker-steam-hour-booster
cp config.env.example config.env
cp .env.example .env
```

Create the external network if your reverse proxy has not already created it:

~~~sh
docker network inspect nginx-proxy-manager >/dev/null 2>&1 ||
  docker network create nginx-proxy-manager
~~~

Edit `config.env` with your Steam account name, initial AppIDs, and dashboard username:

```dotenv
STEAM_USERNAME=your_account_name
STEAM_APP_IDS=367520,1030300
WEB_USERNAME=admin
```

Edit `.env` with the private IP and port Docker should publish:

```dotenv
WEB_BIND_IP=100.x.y.z
WEB_PORT=8080
```

You can find the server's Tailscale IPv4 address with:

```sh
tailscale ip -4
```

Create the private runtime directories and secret files:

```sh
sudo install -d -m 700 -o 10001 -g 10001 state secrets
sudo install -m 600 -o 10001 -g 10001 /dev/null secrets/steam_password
sudo install -m 600 -o 10001 -g 10001 /dev/null secrets/dashboard_password
sudo install -m 600 -o 10001 -g 10001 /dev/null secrets/remote_api_token

read -rsp "Steam password: " STEAM_SECRET && echo
printf '%s' "$STEAM_SECRET" | sudo tee secrets/steam_password >/dev/null
unset STEAM_SECRET

read -rsp "Dashboard password: " DASHBOARD_SECRET && echo
printf '%s' "$DASHBOARD_SECRET" | sudo tee secrets/dashboard_password >/dev/null
unset DASHBOARD_SECRET

openssl rand -hex 32 | sudo tee secrets/remote_api_token >/dev/null
sudo chown 10001:10001 secrets/remote_api_token
sudo chmod 600 secrets/remote_api_token
```

Prepare the public portal state and Steam Web API key:

~~~sh
sudo install -d -m 700 -o 10002 -g 10002 site/state site/secrets
sudo install -m 600 -o 10002 -g 10002 /dev/null site/secrets/steam_web_api_key

read -rsp "Steam Web API key: " STEAM_WEB_KEY && echo
printf '%s' "$STEAM_WEB_KEY" | sudo tee site/secrets/steam_web_api_key >/dev/null
unset STEAM_WEB_KEY
~~~

Build and start:

```sh
docker compose up --build --detach
docker compose ps
```

Open `http://YOUR-TAILSCALE-IP:8080`, sign in with `WEB_USERNAME` and the dashboard password, then submit the current Steam Guard code when the yellow Guard panel appears. When publishing below a reverse-proxy subpath, set `WEB_ROOT_PATH=/hour` and open `https://YOUR-DOMAIN/hour/`.

After the first successful authentication, a private refresh token is stored under `state/`. Normal worker and container restarts reuse it without requesting another Guard code.

### Public portal deployment

Before deploying the full stack, edit the steamsite-app environment in compose.yaml:

- Set SITE_BASE_URL to the exact public HTTPS origin, without a trailing slash.
- Keep SITE_COOKIE_SECURE set to true behind HTTPS.
- Keep STEAM_WEB_API_KEY_FILE pointed at the mounted secret.
- If your reverse-proxy network has another name, update every matching network entry.

Connect the reverse proxy to the same Docker network and forward the public HTTPS host to steamsite on port 5000. The internal gateway then routes the public portal, /hour/, and /api/hour/ to the correct service.

Steam OpenID validates the callback against SITE_BASE_URL exactly. A mismatched scheme, hostname, or port causes login verification to fail.

### Public portal deployment

Before deploying the full stack, edit the steamsite-app environment in compose.yaml:

- Set SITE_BASE_URL to the exact public HTTPS origin, without a trailing slash.
- Keep SITE_COOKIE_SECURE set to true behind HTTPS.
- Keep STEAM_WEB_API_KEY_FILE pointed at the mounted secret.
- If your reverse-proxy network has another name, update every matching network entry.

Connect the reverse proxy to the same Docker network and forward the public HTTPS host to steamsite on port 5000. The internal gateway then routes the public portal, /hour/, and /api/hour/ to the correct service.

Steam OpenID validates the callback against SITE_BASE_URL exactly. A mismatched scheme, hostname, or port causes login verification to fail.

## Configuration

### Application environment (`config.env`)

| Variable | Purpose | Default/example |
| --- | --- | --- |
| `STEAM_USERNAME` | Steam account name, not profile display name | required |
| `STEAM_APP_IDS` | Initial comma/space-separated AppIDs | required |
| `STEAM_PASSWORD_FILE` | Steam password secret in the container | `/run/secrets/steam_password` |
| `STEAM_STATE_DIR` | Private settings/session directory | `/state` |
| `STEAM_AUTOSTART` | Start the worker with the dashboard | `true` |
| `STEAM_WATCHDOG_INTERVAL` | Seconds between stale-worker recovery checks | `30` |
| `LOG_LEVEL` | Python log level | `INFO` |
| `WEB_USERNAME` | Dashboard login name | `admin` |
| `WEB_PASSWORD_FILE` | Dashboard password secret | `/run/secrets/dashboard_password` |
| `REMOTE_API_TOKEN_FILE` | Discord/bot control API token secret | `/run/secrets/remote_api_token` |
| `WEB_INTERNAL_PORT` | Internal Uvicorn port | `8080` |
| `WEB_ROOT_PATH` | Public reverse-proxy path prefix, or empty for root | empty |
| `WEB_COOKIE_SECURE` | Secure-cookie flag; enable only behind HTTPS | `false` |

### Compose environment (`.env`)

| Variable | Purpose | Default |
| --- | --- | --- |
| `WEB_BIND_IP` | Host IP that publishes the dashboard | `127.0.0.1` |
| `WEB_PORT` | Host TCP port | `8080` |

### Public portal environment

| Variable | Purpose | Default/example |
| --- | --- | --- |
| SITE_BASE_URL | Exact HTTPS origin used for OpenID realm and callback validation | https://steam.example.com |
| SITE_COOKIE_SECURE | Marks public-site cookies Secure | true |
| SITE_STATE_DIR | Private site-session key directory | /state |
| SITE_INTERNAL_PORT | Internal FastAPI port | 8000 |
| STEAM_WEB_API_KEY_FILE | Mounted Steam Web API key file | /run/secrets/steam_web_api_key |
| LOG_LEVEL | Python log level | INFO |

Once the dashboard saves an AppID list, `state/settings.json` becomes the source of truth. The `STEAM_APP_IDS` value remains the clean-install fallback.

Static setup/deployment evidence:

- Docker files: `Dockerfile`, `backups/2026-07-30-remote-api/compose.yaml`, `compose.yaml`, `site/app/Dockerfile`, `site/backups/2026-07-30-homepage-live/compose.yaml`, `site/compose.yaml`
- Build/config manifests: `Dockerfile`, `backups/2026-07-30-remote-api/compose.yaml`, `compose.yaml`, `requirements.txt`, `site/app/Dockerfile`, `site/app/requirements.txt`, `site/backups/2026-07-30-homepage-live/compose.yaml`, `site/compose.yaml`
- Configuration-like paths: `.env.example`, `backups/2026-07-30-remote-api/compose.yaml`, `compose.yaml`, `config.env.example`, `site/backups/2026-07-30-homepage-live/compose.yaml`, `site/compose.yaml`

### Command evidence

```text
http://100.x.y.z:8080
```

```sh
git clone https://github.com/parzidev/docker-steam-hour-booster.git
cd docker-steam-hour-booster
cp config.env.example config.env
cp .env.example .env
```

~~~sh
docker network inspect nginx-proxy-manager >/dev/null 2>&1 ||
  docker network create nginx-proxy-manager
~~~

```dotenv
STEAM_USERNAME=your_account_name
STEAM_APP_IDS=367520,1030300
WEB_USERNAME=admin
```

```dotenv
WEB_BIND_IP=100.x.y.z
WEB_PORT=8080
```

```sh
tailscale ip -4
```

```sh
sudo install -d -m 700 -o 10001 -g 10001 state secrets
sudo install -m 600 -o 10001 -g 10001 /dev/null secrets/steam_password
sudo install -m 600 -o 10001 -g 10001 /dev/null secrets/dashboard_password
sudo install -m 600 -o 10001 -g 10001 /dev/null secrets/remote_api_token

read -rsp "Steam password: " STEAM_SECRET && echo
printf '%s' "$STEAM_SECRET" | sudo tee secrets/steam_password >/dev/null
unset STEAM_SECRET

read -rsp "Dashboard password: " DASHBOARD_SECRET && echo
printf '%s' "$DASHBOARD_SECRET" | sudo tee secrets/dashboard_password >/dev/null
unset DASHBOARD_SECRET

openssl rand -hex 32 | sudo tee secrets/remote_api_token >/dev/null
sudo chown 10001:10001 secrets/remote_api_token
sudo chmod 600 secrets/remote_api_token
```

~~~sh
sudo install -d -m 700 -o 10002 -g 10002 site/state site/secrets
sudo install -m 600 -o 10002 -g 10002 /dev/null site/secrets/steam_web_api_key

read -rsp "Steam Web API key: " STEAM_WEB_KEY && echo
printf '%s' "$STEAM_WEB_KEY" | sudo tee site/secrets/steam_web_api_key >/dev/null
unset STEAM_WEB_KEY
~~~

```sh
docker compose up --build --detach
docker compose ps
```

~~~text
GET /api/resolve?q=PROFILE_OR_ID
GET /api/user/STEAM_ID64
GET /api/user/STEAM_ID64/games
GET /api/me
~~~

```text
GET  https://YOUR-DOMAIN/api/hour/status
POST https://YOUR-DOMAIN/api/hour/start
POST https://YOUR-DOMAIN/api/hour/stop
POST https://YOUR-DOMAIN/api/hour/restart
POST https://YOUR-DOMAIN/api/hour/apps/add
POST https://YOUR-DOMAIN/api/hour/apps/remove
PUT  https://YOUR-DOMAIN/api/hour/apps
```

```sh
curl --fail --silent \
  --header "Authorization: Bearer $STEAMHOUR_API_TOKEN" \
  https://YOUR-DOMAIN/api/hour/status
```

## API, integrations, and data flow

# Steam Portal + Docker Hour Booster

[![Tests](https://github.com/parzidev/docker-steam-hour-booster/actions/workflows/tests.yml/badge.svg)](https://github.com/parzidev/docker-steam-hour-booster/actions/workflows/tests.yml)

A self-hosted Steam toolkit composed of a public profile portal and a private Docker dashboard. Resolve Steam identities, inspect public profiles and libraries, sign in with Steam OpenID, manage several idled AppIDs, monitor the Steam worker, and browse account achievements without modifying them.

> [!IMPORTANT]
> This project is not affiliated with or endorsed by Valve. Use it only with accounts you own and at your own risk. You are responsible for complying with Steam's terms and policies.

## What it includes

- Public Steam profile, identity, ban, and owned-game viewer
- SteamID64, SteamID3, account ID, profile URL, and vanity-name resolution
- Steam OpenID sign-in with signed, expiring cookies
- Password-protected web dashboard
- Responsive desktop and mobile interface
- Multiple simultaneous Steam AppIDs
- Game names and artwork loaded from the Steam Store
- Read-only achievement browser with search, status filters, icons, descriptions, and unlock dates
- Add/remove games without editing Compose configuration
- Start, stop, and controlled refresh actions
- Steam Guard code submission from the dashboard
- Live worker state, uptime, and in-memory logs
- Persisted private refresh token across restarts
- Automatic reconnect with exponential backoff and jitter
- Bounded CM connection attempts with automatic stale-worker recovery
- Session-conflict detection with rate-limit-safe retry backoff
- Docker health check and `unless-stopped` restart policy
- Read-only, unprivileged container with dropped capabilities

## Architecture

The repository runs three containers:

| Container | Role | Internal address |
| --- | --- | --- |
| steam | Private Hour dashboard, Steam worker, achievement reader, and Bearer-token remote API | steam:8080 |
| steamsite-app | FastAPI application for Steam identity/profile/library APIs and OpenID sessions | steamsite-app:8000 |
| steamsite | Nginx gateway that serves the public site and routes the private subpaths | steamsite:5000 |

The Nginx gateway uses these routes:

| Public route | Destination |
| --- | --- |
| / | Public Steam portal |
| /user/STEAM_ID64 | Canonical public profile page |
| /hour/ | Password-protected Hour dashboard |
| /api/hour/ | Bearer-token remote-control API |

The public Steam OpenID session and the private Hour dashboard session are deliberately separate. Signing in on the public site proves a SteamID64 identity; it does not grant dashboard access, reveal private Steam data, control the worker, or change achievements.

The achievement page is intentionally read-only. It reads the selected AppID's schema and the configured worker account's current achievement state. There is no achievement unlock, reset, or write endpoint.

## Requirements

- Docker Engine with the Compose plugin
- A Steam account you own
- Steam Guard access for the first client login
- A private dashboard bind address, preferably Tailscale or localhost
- A Steam Web API key for the public profile portal
- An HTTPS domain and reverse proxy for Steam OpenID
- An external Docker network named nginx-proxy-manager, or an equivalent edited Compose/network setup

## Recommended network setup

The dashboard intentionally uses plain HTTP so it can run without a domain or certificate. Bind it to a private Tailscale IP instead of exposing it to the public internet. Tailscale encrypts the connection between your devices.

Example private URL:

```text
http://100.x.y.z:8080
```

The default bind address is `127.0.0.1`, so the dashboard is not remotely reachable until you explicitly change it.

## Quick start

Clone the repository:

```sh
git clone https://github.com/parzidev/docker-steam-hour-booster.git
cd docker-steam-hour-booster
cp config.env.example config.env
cp .env.example .env
```

Create the external network if your reverse proxy has not already created it:

~~~sh
docker network inspect nginx-proxy-manager >/dev/null 2>&1 ||
  docker network create nginx-proxy-manager
~~~

Edit `config.env` with your Steam account name, initial AppIDs, and dashboard username:

```dotenv
STEAM_USERNAME=your_account_name
STEAM_APP_IDS=367520,1030300
WEB_USERNAME=admin
```

Edit `.env` with the private IP and port Docker should publish:

```dotenv
WEB_BIND_IP=100.x.y.z
WEB_PORT=8080
```

You can find the server's Tailscale IPv4 address with:

```sh
tailscale ip -4
```

Create the private runtime directories and secret files:

```sh
sudo install -d -m 700 -o 10001 -g 10001 state secrets
sudo install -m 600 -o 10001 -g 10001 /dev/null secrets/steam_password
sudo install -m 600 -o 10001 -g 10001 /dev/null secrets/dashboard_password
sudo install -m 600 -o 10001 -g 10001 /dev/null secrets/remote_api_token

read -rsp "Steam password: " STEAM_SECRET && echo
printf '%s' "$STEAM_SECRET" | sudo tee secrets/steam_password >/dev/null
unset STEAM_SECRET

read -rsp "Dashboard password: " DASHBOARD_SECRET && echo
printf '%s' "$DASHBOARD_SECRET" | sudo tee secrets/dashboard_password >/dev/null
unset DASHBOARD_SECRET

openssl rand -hex 32 | sudo tee secrets/remote_api_token >/dev/null
sudo chown 10001:10001 secrets/remote_api_token
sudo chmod 600 secrets/remote_api_token
```

Prepare the public portal state and Steam Web API key:

~~~sh
sudo install -d -m 700 -o 10002 -g 10002 site/state site/secrets
sudo install -m 600 -o 10002 -g 10002 /dev/null site/secrets/steam_web_api_key

read -rsp "Steam Web API key: " STEAM_WEB_KEY && echo
printf '%s' "$STEAM_WEB_KEY" | sudo tee site/secrets/steam_web_api_key >/dev/null
unset STEAM_WEB_KEY
~~~

Build and start:

```sh
docker compose up --build --detach
docker compose ps
```

Open `http://YOUR-TAILSCALE-IP:8080`, sign in with `WEB_USERNAME` and the dashboard password, then submit the current Steam Guard code when the yellow Guard panel appears. When publishing below a reverse-proxy subpath, set `WEB_ROOT_PATH=/hour` and open `https://YOUR-DOMAIN/hour/`.

After the first successful authentication, a private refresh token is stored under `state/`. Normal worker and container restarts reuse it without requesting another Guard code.

### Public portal deployment

Before deploying the full stack, edit the steamsite-app environment in compose.yaml:

- Set SITE_BASE_URL to the exact public HTTPS origin, without a trailing slash.
- Keep SITE_COOKIE_SECURE set to true behind HTTPS.
- Keep STEAM_WEB_API_KEY_FILE pointed at the mounted secret.
- If your reverse-proxy network has another name, update every matching network entry.

Connect the reverse proxy to the same Docker network and forward the public HTTPS host to steamsite on port 5000. The internal gateway then routes the public portal, /hour/, and /api/hour/ to the correct service.

Steam OpenID validates the callback against SITE_BASE_URL exactly. A mismatched scheme, hostname, or port causes login verification to fail.

## Dashboard actions

- **Add game:** Enter a numeric Steam AppID. Settings are saved privately and the worker is refreshed.
- **Remove game:** Remove an AppID from its game card. At least one AppID must remain.
- **Start:** Start the Steam worker if it is stopped.
- **Controlled refresh:** Cleanly end the current game session, reconnect, and resume the configured games. This also causes accumulated playtime to be committed sooner.
- **Stop:** Cleanly clear the played games list and disconnect the Steam worker while leaving the dashboard online.
- **Browse achievements:** Enter a numeric Steam AppID, load the achievement catalog, search it, filter by all/open/locked, and inspect descriptions and unlock dates. If the worker is stopped, the dashboard connects it first and may request Steam Guard or mobile approval.

Achievement browsing does not change Steam stats. The dashboard exposes no control for unlocking, resetting, or rewriting achievements.

## Public portal

The public application provides:

- Steam vanity URL, profile URL, SteamID64, SteamID3, and account-ID lookup
- Canonical profile URLs under /user/STEAM_ID64
- Public profile summary and ban information
- Public owned-game lists with total and recent playtime
- Steam OpenID sign-in and a current-user endpoint
- JSON endpoints for profile and owned-game integrations

Main JSON routes:

~~~text
GET /api/resolve?q=PROFILE_OR_ID
GET /api/user/STEAM_ID64
GET /api/user/STEAM_ID64/games
GET /api/me
~~~

Steam privacy settings still apply. OpenID authentication identifies the account but does not bypass a private profile, hidden game details, or a hidden friends list.

## Remote control API

The optional bot API uses an exact Bearer token and never accepts dashboard
cookies or passwords. Keep the token in your bot's environment variables and
send it only over HTTPS.

The remote API controls only worker state and the AppID list. It does not expose dashboard session

Before publishing a public README, confirm the following from code and deployment configuration:

- inbound routes, ports, webhooks, and authentication middleware;
- outbound providers, rate limits, retries, and failure behavior;
- persistence files/databases and backup/restore expectations;
- whether any endpoint can mutate external state.

## Configuration and secrets

Detected names (names only; values were intentionally excluded):

`LOG_LEVEL`, `SITE_BASE_URL`, `SITE_COOKIE_SECURE`, `SITE_INTERNAL_PORT`, `SITE_STATE_DIR`, `STEAM_APP_IDS`, `STEAM_PASSWORD_FILE`, `STEAM_STATE_DIR`, `STEAM_USERNAME`, `STEAM_WEB_API_KEY_FILE`

Configuration paths observed:

- `.env.example`
- `backups/2026-07-30-remote-api/compose.yaml`
- `compose.yaml`
- `config.env.example`
- `site/backups/2026-07-30-homepage-live/compose.yaml`
- `site/compose.yaml`

Do not paste real tokens, passwords, private keys, cookies, or production URLs into this README or a public README. Replace them with placeholders and document where the operator should provision them.

## Security and privacy

## Security model

- Public Steam OpenID and private dashboard authentication are independent.
- The dashboard requires a signed, expiring session cookie.
- Login attempts are rate limited in memory.
- All state-changing API calls require a session-bound CSRF token.
- Cookies are `HttpOnly` and `SameSite=Strict`.
- CSP, frame denial, MIME sniffing, referrer, and permissions headers are enabled.
- `config.env`, `.env`, `secrets/`, and `state/` are excluded from Git and the Docker build context.
- Steam and dashboard passwords are mounted read-only and are never baked into the image.
- Refresh, machine, settings, and web-session keys are stored with mode `0600`.
- The container runs as UID/GID `10001`, drops all Linux capabilities, enables `no-new-privileges`, and uses a read-only root filesystem.
- The public application runs as UID/GID 10002 with a read-only root filesystem.
- Achievement routes are read-only and remain behind the private dashboard session.

Do not expose the HTTP dashboard on a public interface. If public access is unavoidable, put it behind an authenticated HTTPS reverse proxy and set `WEB_COOKIE_SECURE=true`.

If a credential is ever exposed, change the affected password, sign out of other devices from Steam Guard settings, and recreate the private state.

Minimum publication checklist:

- document trust boundaries and the intended network exposure;
- explain authentication and authorization separately;
- state whether logs, uploads, identifiers, or third-party data are retained;
- include a responsible-use note where the project interacts with Steam, Kick, Riot, Spotify, Cloudflare, or other external platforms;
- keep example configuration values synthetic.

## Validation and maintenance

No validation section was detected in the source README. Static scan found the test candidates listed below; commands still need to be confirmed.

Test-like paths were detected, but no tests were executed during this documentation-only scan.

Test-like paths observed:

- `site/app/tests/test_core.py`
- `tests/test_app.py`

CI/workflow and maintenance evidence should be verified before adding badges or claiming release guarantees.

## Known gaps and verification notes

- Repository snapshot was available for static inspection.
- This was a static documentation scan; no repository code, containers, network services, or test suites were executed.
- “Detected” means a filename, README section, manifest, or sampled entrypoint matched the scanner; it is not a security audit.
- README sections may describe an older state than the current code. Compare the published README with the latest default-branch files before committing it upstream.

## Reference README material (sanitized)

The relevant source README is retained below as reference material, with credential-shaped values removed.

# Steam Portal + Docker Hour Booster

[![Tests](https://github.com/parzidev/docker-steam-hour-booster/actions/workflows/tests.yml/badge.svg)](https://github.com/parzidev/docker-steam-hour-booster/actions/workflows/tests.yml)

A self-hosted Steam toolkit composed of a public profile portal and a private Docker dashboard. Resolve Steam identities, inspect public profiles and libraries, sign in with Steam OpenID, manage several idled AppIDs, monitor the Steam worker, and browse account achievements without modifying them.

> [!IMPORTANT]
> This project is not affiliated with or endorsed by Valve. Use it only with accounts you own and at your own risk. You are responsible for complying with Steam's terms and policies.

## What it includes

- Public Steam profile, identity, ban, and owned-game viewer
- SteamID64, SteamID3, account ID, profile URL, and vanity-name resolution
- Steam OpenID sign-in with signed, expiring cookies
- Password-protected web dashboard
- Responsive desktop and mobile interface
- Multiple simultaneous Steam AppIDs
- Game names and artwork loaded from the Steam Store
- Read-only achievement browser with search, status filters, icons, descriptions, and unlock dates
- Add/remove games without editing Compose configuration
- Start, stop, and controlled refresh actions
- Steam Guard code submission from the dashboard
- Live worker state, uptime, and in-memory logs
- Persisted private refresh token across restarts
- Automatic reconnect with exponential backoff and jitter
- Bounded CM connection attempts with automatic stale-worker recovery
- Session-conflict detection with rate-limit-safe retry backoff
- Docker health check and `unless-stopped` restart policy
- Read-only, unprivileged container with dropped capabilities

## Architecture

The repository runs three containers:

| Container | Role | Internal address |
| --- | --- | --- |
| steam | Private Hour dashboard, Steam worker, achievement reader, and Bearer-token remote API | steam:8080 |
| steamsite-app | FastAPI application for Steam identity/profile/library APIs and OpenID sessions | steamsite-app:8000 |
| steamsite | Nginx gateway that serves the public site and routes the private subpaths | steamsite:5000 |

The Nginx gateway uses these routes:

| Public route | Destination |
| --- | --- |
| / | Public Steam portal |
| /user/STEAM_ID64 | Canonical public profile page |
| /hour/ | Password-protected Hour dashboard |
| /api/hour/ | Bearer-token remote-control API |

The public Steam OpenID session and the private Hour dashboard session are deliberately separate. Signing in on the public site proves a SteamID64 identity; it does not grant dashboard access, reveal private Steam data, control the worker, or change achievements.

The achievement page is intentionally read-only. It reads the selected AppID's schema and the configured worker account's current achievement state. There is no achievement unlock, reset, or write endpoint.

## Requirements

- Docker Engine with the Compose plugin
- A Steam account you own
- Steam Guard access for the first client login
- A private dashboard bind address, preferably Tailscale or localhost
- A Steam Web API key for the public profile portal
- An HTTPS domain and reverse proxy for Steam OpenID
- An external Docker network named nginx-proxy-manager, or an equivalent edited Compose/network setup

## Recommended network setup

The dashboard intentionally uses plain HTTP so it can run without a domain or certificate. Bind it to a private Tailscale IP instead of exposing it to the public internet. Tailscale encrypts the connection between your devices.

Example private URL:

```text
http://100.x.y.z:8080
```

The default bind address is `127.0.0.1`, so the dashboard is not remotely reachable until you explicitly change it.

## Quick start

Clone the repository:

```sh
git clone https://github.com/parzidev/docker-steam-hour-booster.git
cd docker-steam-hour-booster
cp config.env.example config.env
cp .env.example .env
```

Create the external network if your reverse proxy has not already created it:

~~~sh
docker network inspect nginx-proxy-manager >/dev/null 2>&1 ||
  docker network create nginx-proxy-manager
~~~

Edit `config.env` with your Steam account name, initial AppIDs, and dashboard username:

```dotenv
STEAM_USERNAME=your_account_name
STEAM_APP_IDS=367520,1030300
WEB_USERNAME=admin
```

Edit `.env` with the private IP and port Docker should publish:

```dotenv
WEB_BIND_IP=100.x.y.z
WEB_PORT=8080
```

You can find the server's Tailscale IPv4 address with:

```sh
tailscale ip -4
```

Create the private runtime directories and secret files:

```sh
sudo install -d -m 700 -o 10001 -g 10001 state secrets
sudo install -m 600 -o 10001 -g 10001 /dev/null secrets/steam_password
sudo install -m 600 -o 10001 -g 10001 /dev/null secrets/dashboard_password
sudo install -m 600 -o 10001 -g 10001 /dev/null secrets/remote_api_token

read -rsp "Steam password: " STEAM_SECRET && echo
printf '%s' "$STEAM_SECRET" | sudo tee secrets/steam_password >/dev/null
unset STEAM_SECRET

read -rsp "Dashboard password: " DASHBOARD_SECRET && echo
printf '%s' "$DASHBOARD_SECRET" | sudo tee secrets/dashboard_password >/dev/null
unset DASHBOARD_SECRET

openssl rand -hex 32 | sudo tee secrets/remote_api_token >/dev/null
sudo chown 10001:10001 secrets/remote_api_token
sudo chmod 600 secrets/remote_api_token
```

Prepare the public portal state and Steam Web API key:

~~~sh
sudo install -d -m 700 -o 10002 -g 10002 site/state site/secrets
sudo install -m 600 -o 10002 -g 10002 /dev/null site/secrets/steam_web_api_key

read -rsp "Steam Web API key: " STEAM_WEB_KEY && echo
printf '%s' "$STEAM_WEB_KEY" | sudo tee site/secrets/steam_web_api_key >/dev/null
unset STEAM_WEB_KEY
~~~

Build and start:

```sh
docker compose up --build --detach
docker compose ps
```

Open `http://YOUR-TAILSCALE-IP:8080`, sign in with `WEB_USERNAME` and the dashboard password, then submit the current Steam Guard code when the yellow Guard panel appears. When publishing below a reverse-proxy subpath, set `WEB_ROOT_PATH=/hour` and open `https://YOUR-DOMAIN/hour/`.

After the first successful authentication, a private refresh token is stored under `state/`. Normal worker and container restarts reuse it without requesting another Guard code.

### Public portal deployment

Before deploying the full stack, edit the steamsite-app environment in compose.yaml:

- Set SITE_BASE_URL to the exact public HTTPS origin, without a trailing slash.
- Keep SITE_COOKIE_SECURE set to true behind HTTPS.
- Keep STEAM_WEB_API_KEY_FILE pointed at the mounted secret.
- If your reverse-proxy network has another name, update every matching network entry.

Connect the reverse proxy to the same Docker network and forward the public HTTPS host to steamsite on port 5000. The internal gateway then routes the public portal, /hour/, and /api/hour/ to the correct service.

Steam OpenID validates the callback against SITE_BASE_URL exactly. A mismatched scheme, hostname, or port causes login verification to fail.

## Dashboard actions

- **Add game:** Enter a numeric Steam AppID. Settings are saved privately and the worker is refreshed.
- **Remove game:** Remove an AppID from its game card. At least one AppID must remain.
- **Start:** Start the Steam worker if it is stopped.
- **Controlled refresh:** Cleanly end the current game session, reconnect, and resume the configured games. This also causes accumulated playtime to be committed sooner.
- **Stop:** Cleanly clear the played games list and disconnect the Steam worker while leaving the dashboard online.
- **Browse achievements:** Enter a numeric Steam AppID, load the achievement catalog, search it, filter by all/open/locked, and inspect descriptions and unlock dates. If the worker is stopped, the dashboard connects it first and may request Steam Guard or mobile approval.

Achievement browsing does not change Steam stats. The dashboard exposes no control for unlocking, resetting, or rewriting achievements.

## Public portal

The public application provides:

- Steam vanity URL, profile URL, SteamID64, SteamID3, and account-ID lookup
- Canonical profile URLs under /user/STEAM_ID64
- Public profile summary and ban information
- Public owned-game lists with total and recent playtime
- Steam OpenID sign-in and a current-user endpoint
- JSON endpoints for profile and owned-game integrations

Main JSON routes:

~~~text
GET /api/resolve?q=PROFILE_OR_ID
GET /api/user/STEAM_ID64
GET /api/user/STEAM_ID64/games
GET /api/me
~~~

Steam privacy settings still apply. OpenID authentication identifies the account but does not bypass a private profile, hidden game details, or a hidden friends list.

## Remote control API

The optional bot API uses an exact Bearer token and never accepts dashboard
cookies or passwords. Keep the token in your bot's environment variables and
send it only over HTTPS.

The remote API controls only worker state and the AppID list. It does not expose dashboard sessions, logs, Steam credentials, Guard codes, achievement data, or achievement-writing operations.

When the recommended reverse-proxy route is configured, the endpoints are:

```text
GET  https://YOUR-DOMAIN/api/hour/status
POST https://YOUR-DOMAIN/api/hour/start
POST https://YOUR-DOMAIN/api/hour/stop
POST https://YOUR-DOMAIN/api/hour/restart
POST https://YOUR-DOMAIN/api/hour/apps/add
POST https://YOUR-DOMAIN/api/hour/apps/remove
PUT  https://YOUR-DOMAIN/api/hour/apps
```

Example status request:

```sh
curl --fail --silent \
  --header "Authorization: Bearer $STEAMHOUR_API_TOKEN" \
  https://YOUR-DOMAIN/api/hour/status
```

Add or remove one game by sending an AppID:

```sh
curl --fail --silent --request POST \
  --header "Authorization: Bearer $STEAMHOUR_API_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{"app_id": 1599600}' \
  https://YOUR-DOMAIN/api/hour/apps/add
```

Replace the full list when a bot command needs one atomic update:

```sh
curl --fail --silent --request PUT \
  --header "Authorization: Bearer $STEAMHOUR_API_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{"app_ids": [367520, 1030300]}' \
  https://YOUR-DOMAIN/api/hour/apps
```

The status response contains only bot-safe operational fields such as worker
state, idling state, AppIDs, uptime, retry delay, and Guard requirement. It does
not include credentials, refresh tokens, dashboard logs, or the Steam account
login name.

## Configuration

### Application environment (`config.env`)

| Variable | Purpose | Default/example |
| --- | --- | --- |
| `STEAM_USERNAME` | Steam account name, not profile display name | required |
| `STEAM_APP_IDS` | Initial comma/space-separated AppIDs | required |
| `STEAM_PASSWORD_FILE` | Steam password secret in the container | `/run/secrets/steam_password` |
| `STEAM_STATE_DIR` | Private settings/session directory | `/state` |
| `STEAM_AUTOSTART` | Start the worker with the dashboard | `true` |
| `STEAM_WATCHDOG_INTERVAL` | Seconds between stale-worker recovery checks | `30` |
| `LOG_LEVEL` | Python log level | `INFO` |
| `WEB_USERNAME` | Dashboard login name | `admin` |
| `WEB_PASSWORD_FILE` | Dashboard password secret | `/run/secrets/dashboard_password` |
| `REMOTE_API_TOKEN_FILE` | Discord/bot control API token secret | `/run/secrets/remote_api_token` |
| `WEB_INTERNAL_PORT` | Internal Uvicorn port | `8080` |
| `WEB_ROOT_PATH` | Public reverse-proxy path prefix, or empty for root | empty |
| `WEB_COOKIE_SECURE` | Secure-cookie flag; enable only behind HTTPS | `false` |

### Compose environment (`.env`)

| Variable | Purpose | Default |
| --- | --- | --- |
| `WEB_BIND_IP` | Host IP that publishes the dashboard | `127.0.0.1` |
| `WEB_PORT` | Host TCP port | `8080` |

### Public portal environment

| Variable | Purpose | Default/example |
| --- | --- | --- |
| SITE_BASE_URL | Exact HTTPS origin used for OpenID realm and callback validation | https://steam.example.com |
| SITE_COOKIE_SECURE | Marks public-site cookies Secure | true |
| SITE_STATE_DIR | Private site-session key directory | /state |
| SITE_INTERNAL_PORT | Internal FastAPI port | 8000 |
| STEAM_WEB_API_KEY_FILE | Mounted Steam Web API key file | /run/secrets/steam_web_api_key |
| LOG_LEVEL | Python log level | INFO |

Once the dashboard saves an AppID list, `state/settings.json` becomes the source of truth. The `STEAM_APP_IDS` value remains the clean-install fallback.

## Operations

```sh
docker compose ps
docker compose logs --follow --tail=100
docker compose restart
docker compose down
```

Update an existing installation:

```sh
git pull
docker compose up --build --detach
```

### Persistent data and backup

The following paths are intentionally excluded from Git and Docker build contexts:

| Path | Contents |
| --- | --- |
| secrets/ | Steam password, dashboard password, and remote API token |
| state/ | Refresh token, machine token, settings, worker status, and dashboard session key |
| site/secrets/ | Steam Web API key |
| site/state/ | Public-site signing key |
| config.env | Account-specific application configuration |
| .env | Host bind address and port |

Back up private state only to encrypted storage. Preserve ownership and mode 0600/0700. Never commit these files or paste their contents into an issue.

## Security model

- Public Steam OpenID and private dashboard authentication are independent.
- The dashboard requires a signed, expiring session cookie.
- Login attempts are rate limited in memory.
- All state-changing API calls require a session-bound CSRF token.
- Cookies are `HttpOnly` and `SameSite=Strict`.
- CSP, frame denial, MIME sniffing, referrer, and permissions headers are enabled.
- `config.env`, `.env`, `secrets/`, and `state/` are excluded from Git and the Docker build context.
- Steam and dashboard passwords are mounted read-only and are never baked into the image.
- Refresh, machine, settings, and web-session keys are stored with mode `0600`.
- The container runs as UID/GID `10001`, drops all Linux capabilities, enables `no-new-privileges`, and uses a read-only root filesystem.
- The public application runs as UID/GID 10002 with a read-only root filesystem.
- Achievement routes are read-only and remain behind the private dashboard session.

Do not expose the HTTP dashboard on a public interface. If public access is unavoidable, put it behind an authenticated HTTPS reverse proxy and set `WEB_COOKIE_SECURE=true`.

If a credential is ever exposed, change the affected password, sign out of other devices from Steam Guard settings, and recreate the private state.

## Troubleshooting

### Steam Guard is requested

Open the dashboard and submit the current five-character email code. If Steam requests mobile approval, approve the sign-in in the Steam mobile app and retry.

### The worker keeps reconnecting

Check the recent steam container logs. Another active client session, a stale token, Steam rate limiting, or an unavailable CM server can delay reconnection. Avoid repeatedly restarting the container because the worker already uses bounded retries and backoff.

### Achievement data does not appear

- Confirm the AppID is numeric and belongs to a game with Steam achievements.
- Confirm the configured worker account can access that game.
- Wait for the worker state to become running.
- Complete any pending Guard or mobile approval.
- Reload after Steam has synchronized the account.

The viewer cannot change a locked achievement; it only reports the state returned by Steam.

### Public login loops or fails

Verify that SITE_BASE_URL exactly matches the browser's HTTPS origin and that the reverse proxy preserves the public host and scheme. Delete stale cookies after changing the origin.

### Games are hidden

Steam's profile and game-details privacy settings determine what the Web API returns. Signing in does not make hidden data visible.

## Development

Run the unit tests:

```sh
python -m pip install --requirement requirements.txt
python -m unittest discover -s tests -v
python -m unittest discover -s site/app/tests -v
```

The Docker build compiles the package and runs the same tests:

```sh
docker build --tag steam-hour-booster:test .
docker build --tag steam-profile-site:test site/app
```

## Repository layout

~~~text
.
├── steamhour/            Steam worker, dashboard, authentication, and remote API
├── steamhour/web_assets/ Dashboard HTML, CSS, and JavaScript
├── site/app/             Public FastAPI Steam portal
├── site/nginx.conf       Gateway routes for portal, Hour UI, and remote API
├── tests/                Hour worker/dashboard tests
├── compose.yaml          Full-stack deployment
├── config.env.example    Hour application configuration template
└── .env.example          Host bind configuration template
~~~

## License

MIT
