import json
import logging
import os
import sys
from datetime import datetime, timezone

import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb
from confluent_kafka import Consumer, KafkaException


LOG = logging.getLogger("orderstream.consumer")

TABLES = {
    "store.public.orders": (
        "orders_current",
        "order_id",
        ("order_id", "order_total_minor", "currency", "created_at", "updated_at"),
    ),
    "store.public.payments": (
        "payments_current",
        "payment_id",
        (
            "payment_id", "order_id", "amount_minor", "status",
            "created_at", "updated_at", "paid_at",
        ),
    ),
    "store.public.shipments": (
        "shipments_current",
        "shipment_id",
        ("shipment_id", "order_id", "shipped_at", "updated_at"),
    ),
}


def warehouse_connection():
    return psycopg.connect(
        host=os.environ.get("WAREHOUSE_HOST", "warehouse-db"),
        dbname=os.environ["WAREHOUSE_DB"],
        user=os.environ["WAREHOUSE_USER"],
        password=os.environ["WAREHOUSE_PASSWORD"],
    )


def apply_message(conn, message):
    topic = message.topic()
    table_name, primary_key, columns = TABLES[topic]
    key = json.loads(message.key()) if message.key() is not None else None
    payload = json.loads(message.value()) if message.value() is not None else None
    tombstone = payload is None

    if payload is not None:
        operation = payload.get("op")
        if operation not in {"r", "c", "u", "d"}:
            raise ValueError(f"Unsupported operation: {operation!r}")
        source_ms = payload.get("source", {}).get("ts_ms")
        source_time = (
            datetime.fromtimestamp(source_ms / 1000, timezone.utc)
            if source_ms is not None else None
        )
    else:
        operation = None
        source_time = None

    # One transaction covers both the immutable log and current-state update.
    with conn.transaction():
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO raw.cdc_events
                    (topic, partition_id, kafka_offset, event_key, payload,
                     operation, source_ts, is_tombstone)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (topic, partition_id, kafka_offset) DO NOTHING
                RETURNING event_id
                """,
                (
                    topic, message.partition(), message.offset(),
                    Jsonb(key) if key is not None else None,
                    Jsonb(payload) if payload is not None else None,
                    operation, source_time, tombstone,
                ),
            )
            inserted = cur.fetchone() is not None
            if not inserted or tombstone:
                return inserted

            row = payload.get("before") if operation == "d" else payload.get("after")
            if not isinstance(row, dict):
                raise ValueError(f"{topic} offset {message.offset()}: missing row")
            entity_id = row.get(primary_key)
            if entity_id is None:
                raise ValueError(f"{topic} offset {message.offset()}: missing {primary_key}")
            if key is not None and key.get(primary_key) != entity_id:
                raise ValueError(f"{topic} offset {message.offset()}: key mismatch")

            fields = (*columns, "partition_id", "last_offset", "is_deleted")
            values = (
                *(row.get(column) for column in columns),
                message.partition(), message.offset(), operation == "d",
            )
            updates = sql.SQL(", ").join(
                sql.SQL("{} = EXCLUDED.{}").format(
                    sql.Identifier(column), sql.Identifier(column)
                )
                for column in fields if column != primary_key
            )
            query = sql.SQL(
                "INSERT INTO stg.{} AS current_row ({}) VALUES ({}) "
                "ON CONFLICT ({}) DO UPDATE SET {} "
                "WHERE current_row.partition_id = EXCLUDED.partition_id "
                "AND current_row.last_offset < EXCLUDED.last_offset"
            ).format(
                sql.Identifier(table_name),
                sql.SQL(", ").join(map(sql.Identifier, fields)),
                sql.SQL(", ").join(sql.Placeholder() for _ in fields),
                sql.Identifier(primary_key),
                updates,
            )
            cur.execute(query, values)
            return True


def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    client = Consumer({
        "bootstrap.servers": os.environ.get(
            "KAFKA_BOOTSTRAP_SERVERS", "kafka:9092"
        ),
        "group.id": os.environ.get(
            "KAFKA_GROUP_ID", "orderstream-warehouse-v1"
        ),
        "auto.offset.reset": "earliest",
        "enable.auto.commit": False,
        "enable.auto.offset.store": False,
    })
    try:
        with warehouse_connection() as conn:
            conn.autocommit = True
            client.subscribe(list(TABLES))
            LOG.info("Consuming %s", ", ".join(TABLES))
            while True:
                message = client.poll(1.0)
                if message is None:
                    continue
                if message.error():
                    raise KafkaException(message.error())
                try:
                    inserted = apply_message(conn, message)
                    # SQL commit has completed before this Kafka commit.
                    if os.environ.get("ORDERSTREAM_FAIL_AFTER_SQL") == f"{message.topic()}:{message.offset()}":
                        LOG.warning("Test fault after SQL commit, before Kafka commit")
                        raise SystemExit(77)
                    client.commit(message=message, asynchronous=False)
                    LOG.info(
                        "topic=%s partition=%s offset=%s inserted=%s",
                        message.topic(), message.partition(),
                        message.offset(), inserted,
                    )
                    if os.environ.get("ORDERSTREAM_STOP_AFTER_COMMIT") == f"{message.topic()}:{message.offset()}":
                        return
                except Exception:
                    LOG.exception(
                        "Failed at topic=%s partition=%s offset=%s",
                        message.topic(), message.partition(), message.offset(),
                    )
                    raise
    finally:
        client.close()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        sys.exit(1)
