#!/usr/bin/env bash
set -euo pipefail

python3 - <<'PY'
import json
import urllib.request
from pathlib import Path

values = {}
for line in Path(".env").read_text(encoding="utf-8-sig").splitlines():
    line = line.strip()
    if line and not line.startswith("#") and "=" in line:
        key, value = line.split("=", 1)
        values[key] = value

password = values.get("CDC_PASSWORD")
if not password:
    raise SystemExit("CDC_PASSWORD is missing from .env")

config = json.loads(Path("connect/store.template.json").read_text(encoding="utf-8-sig"))
config["database.password"] = password
body = json.dumps(config).encode("utf-8")
request = urllib.request.Request(
    "http://127.0.0.1:8083/connectors/store-cdc/config",
    data=body,
    headers={"Content-Type": "application/json"},
    method="PUT",
)
try:
    with urllib.request.urlopen(request, timeout=20) as response:
        print(f"Connector configuration accepted: HTTP {response.status}")
except urllib.error.HTTPError as error:
    print(f"Connector registration failed: HTTP {error.code}")
    raise SystemExit(1)
PY