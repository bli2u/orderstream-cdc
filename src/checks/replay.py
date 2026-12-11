import argparse
import os
import time

from confluent_kafka import Consumer, TopicPartition

from src.consumer.__main__ import TABLES, apply_message, warehouse_connection


def totals(conn):
    with conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM raw.cdc_events")
        raw_count = cur.fetchone()[0]
        cur.execute("SELECT coalesce(sum(paid_minor), 0) FROM mart.order_status")
        paid_minor = cur.fetchone()[0]
    return raw_count, paid_minor


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--timeout", type=int, default=120)
    args = parser.parse_args()

    client = Consumer({
        "bootstrap.servers": os.environ.get(
            "KAFKA_BOOTSTRAP_SERVERS", "kafka:9092"
        ),
        "group.id": f"orderstream-replay-check-{os.getpid()}-{int(time.time())}",
        "enable.auto.commit": False,
        "auto.offset.reset": "earliest",
    })
    try:
        partitions = [TopicPartition(topic, 0) for topic in TABLES]
        targets = {}
        for partition in partitions:
            low, high = client.get_watermark_offsets(partition, timeout=10)
            if low != 0:
                raise RuntimeError(
                    f"{partition.topic}: earliest retained offset is {low}, not 0"
                )
            targets[partition.topic] = high
        client.assign([TopicPartition(topic, 0, 0) for topic in TABLES])
        seen = {topic: 0 for topic in TABLES}
        deadline = time.monotonic() + args.timeout

        with warehouse_connection() as conn:
            conn.autocommit = True
            before = totals(conn)
            while any(seen[topic] < targets[topic] for topic in TABLES):
                if time.monotonic() >= deadline:
                    raise TimeoutError(f"Replay timed out: {seen=} {targets=}")
                message = client.poll(1.0)
                if message is None:
                    continue
                if message.error():
                    raise RuntimeError(str(message.error()))
                topic = message.topic()
                if message.offset() >= targets[topic]:
                    continue
                apply_message(conn, message)
                seen[topic] = max(seen[topic], message.offset() + 1)

            after = totals(conn)
            if before != after:
                raise AssertionError(f"Warehouse changed: {before=} {after=}")
            print(
                f"PASS replay events={sum(targets.values())} "
                f"raw_before={before[0]} raw_after={after[0]} "
                f"paid_minor_before={before[1]} paid_minor_after={after[1]}"
            )
    finally:
        client.close()


if __name__ == "__main__":
    main()