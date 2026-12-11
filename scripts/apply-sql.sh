#!/usr/bin/env bash
set -euo pipefail

docker compose exec -T source-db sh -c \
  'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' \
  < sql/source/001_store.sql
