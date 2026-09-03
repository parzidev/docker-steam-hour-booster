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
