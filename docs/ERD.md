# OrderStream ERD

## Source database: store

```mermaid
erDiagram
    orders ||--o{ payments : "payment attempts"
    orders ||--o| shipments : "shipment"
    orders {
        text order_id PK
        bigint order_total_minor
        char currency
        timestamptz created_at
        timestamptz updated_at
    }
    payments {
        text payment_id PK
        text order_id FK
        bigint amount_minor
        text status
        timestamptz created_at
        timestamptz updated_at
        timestamptz paid_at
    }
    shipments {
        text shipment_id PK
        text order_id FK
        timestamptz shipped_at
        timestamptz updated_at
    }

```
## Analytics database: analytics

```mermaid
erDiagram
    orders_current ||--o{ payments_current : "join by order_id"
    orders_current ||--o| shipments_current : "join by order_id"
    cdc_events {
        bigint event_id PK
        text topic
        int partition_id
        bigint kafka_offset
        jsonb event_key
        jsonb payload
        text operation
        boolean is_tombstone
    }
    orders_current {
        text order_id PK
        bigint order_total_minor
        bigint last_offset
        boolean is_deleted
    }
    payments_current {
        text payment_id PK
        text order_id
        bigint amount_minor
        text status
        bigint last_offset
        boolean is_deleted
    }
    shipments_current {
        text shipment_id PK
        text order_id
        timestamptz shipped_at
        bigint last_offset
        boolean is_deleted
    }

```
In the source database, order_id uses foreign keys. In staging, order_id is a logical join without foreign keys because Kafka topics can arrive in different orders.
raw.cdc_events is unique by topic, partition_id, and kafka_offset.
Reporting views: mart.order_status, mart.daily_payments, and mart.fulfillment_backlog.
