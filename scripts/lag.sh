#!/usr/bin/env bash
set -euo pipefail
group="${1:-orderstream-warehouse-v1}"
docker compose exec -T kafka /opt/kafka/bin/kafka-consumer-groups.sh \
  --bootstrap-server kafka:9092 --describe --group "$group"