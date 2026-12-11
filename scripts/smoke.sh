#!/usr/bin/env bash
set -euo pipefail

docker compose --profile tools build toolbox
docker compose --profile tools run --rm toolbox \
  python -m src.simulator fixture --case-id F01
docker compose --profile tools run --rm toolbox \
  python -m src.simulator fixture --case-id F01
docker compose --profile tools run --rm toolbox \
  python -m src.checks reconcile --case-id F01 --timeout 120

stats=$(docker compose exec -T source-db sh -c \
  'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -At' <<'SQL'
SELECT
  (SELECT count(*) FROM orders WHERE order_id LIKE 'F01-%'),
  (SELECT count(*) FROM payments WHERE order_id LIKE 'F01-%'),
  (SELECT count(*) FROM payments
   WHERE order_id LIKE 'F01-%' AND status = 'succeeded'),
  (SELECT coalesce(sum(amount_minor), 0) FROM payments
   WHERE order_id LIKE 'F01-%' AND status = 'succeeded'),
  (SELECT count(*) FROM shipments WHERE order_id LIKE 'F01-%');
SQL
)
if [[ "$stats" != "3|4|2|70000|1" ]]; then
  echo "FAIL F01 source counts: $stats" >&2
  exit 1
fi

statuses=$(docker compose exec -T warehouse-db sh -c \
  'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -At' <<'SQL'
SELECT string_agg(status, '|' ORDER BY order_id)
FROM mart.order_status WHERE order_id LIKE 'F01-%';
SQL
)
if [[ "$statuses" != "shipped|paid_awaiting_shipment|awaiting_payment" ]]; then
  echo "FAIL F01 warehouse statuses: $statuses" >&2
  exit 1
fi
echo "PASS smoke F01 source=$stats statuses=$statuses"