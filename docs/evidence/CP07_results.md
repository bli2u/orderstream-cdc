# CP-07 reliability and performance evidence

Environment: GitHub Codespaces, 2 CPUs, approximately 8 GiB RAM,
Docker Compose v5.6.1. Source and warehouse: PostgreSQL 16.
Kafka: apache/kafka 4.1.1. Connect: Debezium 3.3.2.Final.

## Consumer outage: `outage01`

With the consumer stopped, 100 generated orders produced Kafka lag of
100 orders + 100 payments + 33 shipments = 233 events. After restart,
lag returned to zero on all three topics. All 100 orders appeared in
the warehouse. Full reconciliation passed with zero differences.

## Replay

Read 264 events from offset zero through captured end offsets using
an independent group. `raw.cdc_events` stayed 264 before and after;
paid_minor stayed 33988200 before and after. Reconciliation passed.

## Load: `load01`

1000 orders, seed 2026, yielded 2333 insert events:
1000 orders + 1000 payments + 333 shipments. Full reconciliation
passed: 1111 total orders, paid_minor 385336900, backlog 371,
differences 0.

Duration from recorded generator start to last warehouse raw arrival:
24.410 seconds. Throughput: 95.58 events/second.
For these 2333 events, p50 source-to-raw arrival was 10739.2 ms;
p95 was 19607.2 ms. Measurements use raw.received_at minus
Debezium source.ts_ms on the same Codespace host, excluding snapshot,
tombstones, and the consumer outage. The simulator writes this batch
in one transaction; its changes become visible to CDC after commit.
These results describe this local workload, not production capacity.

## Crash after SQL commit
A test consumer group stopped with exit code 77 after SQL commit and before Kafka offset commit. Restarting the same group read store.public.orders partition 0 offset 0 again with inserted=False. Raw events remained 2597 and paid_minor remained 385336900. Full reconciliation passed with zero differences.
