#!/usr/bin/env bash
set -euo pipefail
docker compose --profile tools run --rm toolbox \
  python -m src.checks.replay --timeout 120