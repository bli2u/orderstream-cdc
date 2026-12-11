# OrderStream CDC

![OrderStream dashboard showing payments, fulfillment, and the F01-A order filter](docs/evidence/dashboard-overview.webp)

An end-to-end data engineering project that captures changes to orders, payments, and shipments from PostgreSQL and delivers them to an analytics warehouse.

## Architecture

```mermaid
flowchart LR
    A["PostgreSQL store"] --> B["Debezium Connect"]
    B --> C["Kafka"]
    C --> D["Python consumer"]
    D --> E["PostgreSQL warehouse"]
    E --> F["Metabase"]
```

The warehouse stores change events in `raw.cdc_events`, current records in `stg`, and reporting views in `mart`. See the [ERD](docs/ERD.md).

## Quick start

Run these commands in Bash from the repository root. Docker Compose, Python 3, and curl are required.

```bash
bash scripts/bootstrap.sh
bash scripts/test.sh
bash scripts/smoke.sh
```

Bootstrap creates `.env` from `.env.example` when needed, starts the services, applies SQL, registers the Debezium connector, and starts the consumer and Metabase. To omit Metabase, use `bash scripts/bootstrap.sh --no-metabase`.

The smoke test loads fixture F01 twice, checks reconciliation, and verifies the expected source records and warehouse statuses. GitHub Actions runs the same bootstrap and tests on pushes and pull requests.

## Explore the dashboard

Metabase runs on port `3000`. Open the forwarded port in Codespaces. The [dashboard guide](docs/dashboard/README.md) and [saved SQL](docs/dashboard/cards.sql) explain how to recreate its cards in a fresh environment.

The dashboard includes total and daily received amounts, paid orders awaiting shipment, payment-to-shipment time, and an order tracker. See the [before](docs/evidence/live02-before.webp) and [after](docs/evidence/live02-after.webp) screenshots of a shipment.

### Live order update

A successful payment for `LIVE02` increased received payments by EGP 300 and added the order to the fulfillment backlog. Shipping it removed the order from the backlog while the received amount stayed the same.

**After payment, before shipment**

![Dashboard after LIVE02 payment](docs/evidence/live02-before.webp)

**After shipment**

![Dashboard after LIVE02 shipment](docs/evidence/live02-after.webp)

## Reliability and results

The consumer writes a raw event and staging updates in one SQL transaction before committing its Kafka offset. Reprocessing an event does not create a duplicate raw record.

The [CP-07 results](docs/evidence/CP07_results.md) document an outage recovery test, a replay test, and a fault injected between SQL commit and Kafka commit. A 1,000-order load run produced 2,333 change events at 95.58 events/second in that Codespace run. These are development-environment measurements, not production guarantees.

## Project files

- [ERD](docs/ERD.md)
- [Dashboard guide](docs/dashboard/README.md)
- [Progress](docs/PROGRESS.md)
- [Master plan](docs/MASTER_PLAN.md)
- [CI workflow](.github/workflows/ci.yml)

`.env.example` contains local development credentials. Replace them before using the stack outside a local development environment.
