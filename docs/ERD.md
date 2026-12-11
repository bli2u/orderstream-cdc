# OrderStream ERD

```mermaid
erDiagram
orders ||--o{ payments : attempts
orders ||--o| shipments : shipment
orders {
text order_id PK
bigint order_total_minor
}
payments {
text payment_id PK
text order_id FK
text status
}
shipments {
text shipment_id PK
text order_id FK
}
```

The warehouse stores CDC events in raw.cdc_events, current rows in stg, and reporting views in mart. Staging joins use order_id without foreign keys because Kafka topics can arrive in different order.
