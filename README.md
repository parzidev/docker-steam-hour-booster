# Docker Steam Hour Booster

[![Tests](https://github.com/parzidev/docker-steam-hour-booster/actions/workflows/tests.yml/badge.svg)](https://github.com/parzidev/docker-steam-hour-booster/actions/workflows/tests.yml)

A self-hosted Steam playtime dashboard for Docker. Manage multiple AppIDs, submit the first Steam Guard code, watch connection state and logs, and control the Steam worker from a responsive web interface.

> [!IMPORTANT]
> This project is not affiliated with or endorsed by Valve. Use it only with accounts you own and at your own risk. You are responsible for complying with Steam's terms and policies.

## What it includes

- Password-protected web dashboard
- Responsive desktop and mobile interface
- Multiple simultaneous Steam AppIDs
- Game names and artwork loaded from the Steam Store
- Add/remove games without editing Compose configuration
- Start, stop, and controlled refresh actions
- Steam Guard code submission from the dashboard
- Live worker state, uptime, and in-memory logs
- Persisted private refresh token across restarts
- Automatic reconnect with exponential backoff and jitter
- Docker health check and `unless-stopped` restart policy
- Read-only, unprivileged container with dropped capabilities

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

read -rsp "Steam password: " STEAM_SECRET && echo
printf '%s' "$STEAM_SECRET" | sudo tee secrets/steam_password >/dev/null
unset STEAM_SECRET

read -rsp "Dashboard password: " DASHBOARD_SECRET && echo
printf '%s' "$DASHBOARD_SECRET" | sudo tee secrets/dashboard_password >/dev/null
unset DASHBOARD_SECRET
```

Build and start:

```sh
docker compose up --build --detach
docker compose ps
```

Open `http://YOUR-TAILSCALE-IP:8080`, sign in with `WEB_USERNAME` and the dashboard password, then submit the current Steam Guard code when the yellow Guard panel appears. The code is normalized to uppercase automatically.

After the first successful authentication, a private refresh token is stored under `state/`. Normal worker and container restarts reuse it without requesting another Guard code.

## Dashboard actions

- **Add game:** Enter a numeric Steam AppID. Settings are saved privately and the worker is refreshed.
- **Remove game:** Remove an AppID from its game card. At least one AppID must remain.
- **Start:** Start the Steam worker if it is stopped.
- **Controlled refresh:** Cleanly end the current game session, reconnect, and resume the configured games. This also causes accumulated playtime to be committed sooner.
- **Stop:** Cleanly clear the played games list and disconnect the Steam worker while leaving the dashboard online.

## Configuration

### Application environment (`config.env`)

| Variable | Purpose | Default/example |
| --- | --- | --- |
| `STEAM_USERNAME` | Steam account name, not profile display name | required |
| `STEAM_APP_IDS` | Initial comma/space-separated AppIDs | required |
| `STEAM_PASSWORD_FILE` | Steam password secret in the container | `/run/secrets/steam_password` |
| `STEAM_STATE_DIR` | Private settings/session directory | `/state` |
| `STEAM_AUTOSTART` | Start the worker with the dashboard | `true` |
| `LOG_LEVEL` | Python log level | `INFO` |
| `WEB_USERNAME` | Dashboard login name | `admin` |
| `WEB_PASSWORD_FILE` | Dashboard password secret | `/run/secrets/dashboard_password` |
| `WEB_INTERNAL_PORT` | Internal Uvicorn port | `8080` |
| `WEB_COOKIE_SECURE` | Secure-cookie flag; enable only behind HTTPS | `false` |

### Compose environment (`.env`)

| Variable | Purpose | Default |
| --- | --- | --- |
| `WEB_BIND_IP` | Host IP that publishes the dashboard | `127.0.0.1` |
| `WEB_PORT` | Host TCP port | `8080` |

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

## Security model

- The dashboard requires a signed, expiring session cookie.
- Login attempts are rate limited in memory.
- All state-changing API calls require a session-bound CSRF token.
- Cookies are `HttpOnly` and `SameSite=Strict`.
- CSP, frame denial, MIME sniffing, referrer, and permissions headers are enabled.
- `config.env`, `.env`, `secrets/`, and `state/` are excluded from Git and the Docker build context.
- Steam and dashboard passwords are mounted read-only and are never baked into the image.
- Refresh, machine, settings, and web-session keys are stored with mode `0600`.
- The container runs as UID/GID `10001`, drops all Linux capabilities, enables `no-new-privileges`, and uses a read-only root filesystem.

Do not expose the HTTP dashboard on a public interface. If public access is unavoidable, put it behind an authenticated HTTPS reverse proxy and set `WEB_COOKIE_SECURE=true`.

If a credential is ever exposed, change the affected password, sign out of other devices from Steam Guard settings, and recreate the private state.

## Development

Run the unit tests:

```sh
python -m pip install --requirement requirements.txt
python -m unittest discover -s tests -v
```

The Docker build compiles the package and runs the same tests:

```sh
docker build --tag steam-hour-booster:test .
```

## License

MIT
