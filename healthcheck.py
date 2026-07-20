from __future__ import annotations

import json
import os
import urllib.request


port = int(os.getenv("WEB_INTERNAL_PORT", "8080"))
request = urllib.request.Request(
    f"http://127.0.0.1:{port}/healthz",
    headers={"accept": "application/json"},
)

try:
    with urllib.request.urlopen(request, timeout=3) as response:
        payload = json.load(response)
        healthy = response.status == 200 and payload.get("ok") is True
except (OSError, ValueError, TypeError):
    healthy = False

raise SystemExit(0 if healthy else 1)
