#!/usr/bin/env bash
set -euo pipefail

if [[ ! -f .env ]]; then
  echo "Missing .env; copy .env.example to .env first" >&2
  exit 1
fi
CDC_PASSWORD=$(sed -n 's/^CDC_PASSWORD=//p' .env | tail -n 1)
: "${CDC_PASSWORD:?CDC_PASSWORD is required in .env}"
READER_PASSWORD=$(sed -n 's/^READER_PASSWORD=//p' .env | tail -n 1)
: "${READER_PASSWORD:?READER_PASSWORD is required in .env}"

docker compose exec -T source-db sh -c \
  'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' \
  < sql/source/001_store.sql

docker compose exec -T -e CDC_PASSWORD="$CDC_PASSWORD" source-db sh -c \
  'psql -v ON_ERROR_STOP=1 -v cdc_password="$CDC_PASSWORD" -U "$POSTGRES_USER" -d "$POSTGRES_DB"' \
  < sql/source/002_cdc_role.sql

docker compose exec -T warehouse-db sh -c \
  'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' \
  < sql/warehouse/001_staging.sql

docker compose exec -T warehouse-db sh -c \
  'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' \
  < sql/warehouse/003_marts.sql
docker compose exec -T -e READER_PASSWORD="$READER_PASSWORD" warehouse-db sh -c \
  'psql -v ON_ERROR_STOP=1 -v reader_password="$READER_PASSWORD" -U "$POSTGRES_USER" -d "$POSTGRES_DB"' \
  < sql/warehouse/002_access.sql