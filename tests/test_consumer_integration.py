import json

import pytest

from src.consumer.__main__ import apply_message, warehouse_connection


class Message:
    def __init__(self, key, payload, offset):
        self._key = json.dumps(key).encode()
        self._value = json.dumps(payload).encode()
        self._offset = offset

    def topic(self):
        return "store.public.orders"

    def partition(self):
        return 0

    def offset(self):
        return self._offset

    def key(self):
        return self._key

    def value(self):
        return self._value


def test_replay_and_rollback():
    with warehouse_connection() as conn:
        conn.autocommit = True
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT event_key, payload
                FROM raw.cdc_events
                WHERE topic = 'store.public.orders'
                  AND partition_id = 0 AND kafka_offset = 8
                """
            )
            saved = cur.fetchone()
            assert saved is not None, "Run CP-03 and CP-04 first"
            cur.execute("SELECT count(*) FROM raw.cdc_events")
            count_before = cur.fetchone()[0]

        # Same topic/partition/offset must have no second effect.
        assert apply_message(conn, Message(*saved, offset=8)) is False

        # A new offset with a mismatched key must roll back its raw insert.
        bad_key = {"order_id": "WRONG-ID"}
        with pytest.raises(ValueError, match="key mismatch"):
            apply_message(conn, Message(bad_key, saved[1], offset=999999))

        with conn.cursor() as cur:
            cur.execute("SELECT count(*) FROM raw.cdc_events")
            assert cur.fetchone()[0] == count_before
            cur.execute(
                """
                SELECT count(*) FROM raw.cdc_events
                WHERE topic = 'store.public.orders'
                  AND partition_id = 0 AND kafka_offset = 999999
                """
            )
            assert cur.fetchone()[0] == 0
            cur.execute(
                """
                SELECT order_total_minor, last_offset
                FROM stg.orders_current WHERE order_id = 'LIVE01'
                """
            )
            assert cur.fetchone() == (15000, 8)