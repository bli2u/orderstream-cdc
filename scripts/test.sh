#!/usr/bin/env bash
set -euo pipefail
docker compose --profile tools build toolbox
docker compose --profile tools run --rm toolbox \
  python -m pytest -q tests/test_simulator_unit.py