#!/usr/bin/env bash
set -euo pipefail

topic="${1:?Usage: bash scripts/topic-sample.sh TOPIC [OFFSET]}"
case "$topic" in
  store.public.orders|store.public.payments|store.public.shipments) ;;
  *) echo "Unknown data topic: $topic" >&2; exit 2 ;;
esac

if [[ $# -ge 2 ]]; then
  docker compose exec -T kafka /opt/kafka/bin/kafka-console-consumer.sh \
    --bootstrap-server kafka:9092 --topic "$topic" \
    --partition 0 --offset "$2" --max-messages 1 --timeout-ms 10000
else
  docker compose exec -T kafka /opt/kafka/bin/kafka-console-consumer.sh \
    --bootstrap-server kafka:9092 --topic "$topic" \
    --from-beginning --max-messages 1 --timeout-ms 10000
fi