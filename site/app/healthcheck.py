from __future__ import annotations

import json
import urllib.request


try:
    with urllib.request.urlopen("http://127.0.0.1:8000/healthz", timeout=3) as response:
        payload = json.load(response)
        healthy = response.status == 200 and payload.get("ok") is True
except (OSError, TypeError, ValueError):
    healthy = False

raise SystemExit(0 if healthy else 1)
