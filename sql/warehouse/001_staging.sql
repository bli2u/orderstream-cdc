CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS stg;
CREATE SCHEMA IF NOT EXISTS mart;

CREATE TABLE IF NOT EXISTS raw.cdc_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    topic TEXT NOT NULL,
    partition_id INTEGER NOT NULL,
    kafka_offset BIGINT NOT NULL,
    event_key JSONB,
    payload JSONB,
    operation TEXT,
    source_ts TIMESTAMPTZ,
    received_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    is_tombstone BOOLEAN NOT NULL DEFAULT false,
    UNIQUE (topic, partition_id, kafka_offset)
);

CREATE TABLE IF NOT EXISTS stg.orders_current (
    order_id TEXT PRIMARY KEY,
    order_total_minor BIGINT,
    currency CHAR(3),
    created_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ,
    partition_id INTEGER NOT NULL,
    last_offset BIGINT NOT NULL,
    is_deleted BOOLEAN NOT NULL DEFAULT false
);

CREATE TABLE IF NOT EXISTS stg.payments_current (
    payment_id TEXT PRIMARY KEY,
    order_id TEXT,
    amount_minor BIGINT,
    status TEXT,
    created_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ,
    paid_at TIMESTAMPTZ,
    partition_id INTEGER NOT NULL,
    last_offset BIGINT NOT NULL,
    is_deleted BOOLEAN NOT NULL DEFAULT false
);

CREATE INDEX IF NOT EXISTS payments_current_order_idx
    ON stg.payments_current(order_id);

CREATE TABLE IF NOT EXISTS stg.shipments_current (
    shipment_id TEXT PRIMARY KEY,
    order_id TEXT,
    shipped_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ,
    partition_id INTEGER NOT NULL,
    last_offset BIGINT NOT NULL,
    is_deleted BOOLEAN NOT NULL DEFAULT false
);

CREATE INDEX IF NOT EXISTS shipments_current_order_idx
    ON stg.shipments_current(order_id);
