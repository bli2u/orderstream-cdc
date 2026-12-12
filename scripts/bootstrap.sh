#!/usr/bin/env bash
set -euo pipefail

if [[ "${1:-}" != "" && "${1:-}" != "--no-metabase" ]]; then
  echo "Usage: bash scripts/bootstrap.sh [--no-metabase]" >&2
  exit 2
fi

if [[ ! -f .env ]]; then
  cp .env.example .env
  echo "Created local .env from .env.example"
fi

docker compose config --quiet
docker compose up -d --wait source-db warehouse-db kafka connect

curl --retry 24 --retry-delay 5 --retry-all-errors \
  --max-time 5 -fsS http://127.0.0.1:8083/connector-plugins >/dev/null

bash scripts/apply-sql.sh
bash scripts/register-connector.sh

python3 - <<'PY'
import json
import time
import urllib.request
import urllib.error

url = "http://127.0.0.1:8083/connectors/store-cdc/status"
for attempt in range(60):
    try:
        with urllib.request.urlopen(url, timeout=5) as response:
            status = json.load(response)
    except urllib.error.HTTPError as exc:
        if exc.code not in (404, 502, 503, 504):
            raise
        time.sleep(2)
        continue
    except (urllib.error.URLError, TimeoutError, ConnectionError):
        time.sleep(2)
        continue
    tasks = status.get("tasks", [])
    if status["connector"]["state"] == "FAILED" or any(
        task["state"] == "FAILED" for task in tasks
    ):
        raise SystemExit(f"Connector failed: {status}")
    if status["connector"]["state"] == "RUNNING" and tasks and all(
        task["state"] == "RUNNING" for task in tasks
    ):
        print("CDC connector and task RUNNING")
        break
    time.sleep(2)
else:
    raise SystemExit("Connector task did not become RUNNING within 120 seconds")
PY

docker compose --profile pipeline up -d --build consumer
if [[ "${1:-}" != "--no-metabase" ]]; then
  docker compose up -d metabase
fi
docker compose ps
