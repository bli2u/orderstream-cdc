import argparse
import os
import sys
import time

import psycopg


def connect_source():
    return psycopg.connect(
        host=os.environ.get("SOURCE_HOST", "source-db"),
        dbname=os.environ["SOURCE_DB"],
        user=os.environ["SOURCE_USER"],
        password=os.environ["SOURCE_PASSWORD"],
    )


def connect_warehouse():
    return psycopg.connect(
        host=os.environ.get("WAREHOUSE_HOST", "warehouse-db"),
        dbname=os.environ["WAREHOUSE_DB"],
        user=os.environ["WAREHOUSE_USER"],
        password=os.environ["WAREHOUSE_PASSWORD"],
    )


def fetch_rows(conn, query, pattern):
    with conn.cursor() as cur:
        cur.execute(query, (pattern,))
        return {row[0]: row[1:] for row in cur.fetchall()}


def compare(source, warehouse, case_id):
    pattern = f"{case_id}-%" if case_id else "%"
    differences = []

    # Expected values come directly from the store, not from staging or marts.
    expected = fetch_rows(
        source,
        """
        SELECT
            o.order_id,
            (SELECT count(*) FROM public.payments p
             WHERE p.order_id = o.order_id)::INTEGER,
            coalesce(
                (SELECT sum(p.amount_minor) FROM public.payments p
                 WHERE p.order_id = o.order_id AND p.status = 'succeeded'),
                0
            )::BIGINT,
            CASE
                WHEN EXISTS (
                    SELECT 1 FROM public.payments p
                    WHERE p.order_id = o.order_id AND p.status = 'succeeded'
                ) AND EXISTS (
                    SELECT 1 FROM public.shipments s WHERE s.order_id = o.order_id
                ) THEN 'shipped'
                WHEN EXISTS (
                    SELECT 1 FROM public.payments p
                    WHERE p.order_id = o.order_id AND p.status = 'succeeded'
                ) THEN 'paid_awaiting_shipment'
                ELSE 'awaiting_payment'
            END
        FROM public.orders o
        WHERE o.order_id LIKE %s
        """,
        pattern,
    )
    actual = fetch_rows(
        warehouse,
        """
        SELECT order_id, payment_attempts, paid_minor, status
        FROM mart.order_status WHERE order_id LIKE %s
        """,
        pattern,
    )
    for order_id in sorted(expected.keys() | actual.keys()):
        if expected.get(order_id) != actual.get(order_id):
            differences.append(
                f"{order_id}: source={expected.get(order_id)}, "
                f"warehouse={actual.get(order_id)}"
            )

    for table, identifier in (
        ("orders", "order_id"),
        ("payments", "payment_id"),
        ("shipments", "shipment_id"),
    ):
        source_ids = fetch_rows(
            source,
            f"""
            SELECT {identifier}, order_id FROM public.{table}
            WHERE order_id LIKE %s
            """,
            pattern,
        )
        warehouse_ids = fetch_rows(
            warehouse,
            f"""
            SELECT {identifier}, order_id FROM stg.{table}_current
            WHERE NOT is_deleted AND order_id LIKE %s
            """,
            pattern,
        )
        if source_ids != warehouse_ids:
            differences.append(
                f"{table} IDs differ: source={sorted(source_ids)}, "
                f"warehouse={sorted(warehouse_ids)}"
            )

    expected_backlog = {
        key for key, row in expected.items()
        if row[2] == "paid_awaiting_shipment"
    }
    actual_backlog = set(
        fetch_rows(
            warehouse,
            "SELECT order_id, paid_minor FROM mart.fulfillment_backlog "
            "WHERE order_id LIKE %s",
            pattern,
        )
    )
    if expected_backlog != actual_backlog:
        differences.append(
            f"backlog differs: source={sorted(expected_backlog)}, "
            f"warehouse={sorted(actual_backlog)}"
        )

    with source.cursor() as cur:
        cur.execute(
            """
            SELECT count(*) FROM public.payments p
            JOIN public.orders o ON o.order_id = p.order_id
            WHERE o.order_id LIKE %s AND p.status = 'succeeded'
              AND (p.amount_minor <> o.order_total_minor
                   OR p.paid_at IS NULL OR p.paid_at < o.created_at)
            """,
            (pattern,),
        )
        bad_payments = cur.fetchone()[0]
        cur.execute(
            """
            SELECT count(*) FROM public.shipments s
            WHERE s.order_id LIKE %s AND NOT EXISTS (
                SELECT 1 FROM public.payments p
                WHERE p.order_id = s.order_id AND p.status = 'succeeded'
                  AND p.paid_at <= s.shipped_at
            )
            """,
            (pattern,),
        )
        bad_shipments = cur.fetchone()[0]

    if bad_payments or bad_shipments:
        differences.append(
            f"quality violations: payments={bad_payments}, "
            f"shipments={bad_shipments}"
        )
    return differences, expected


def main():
    parser = argparse.ArgumentParser(description="Reconcile store and warehouse")
    parser.add_argument("command", choices=["reconcile"])
    parser.add_argument("--case-id")
    parser.add_argument("--timeout", type=int, default=60)
    args = parser.parse_args()
    if args.timeout < 0:
        parser.error("--timeout must be nonnegative")

    deadline = time.monotonic() + args.timeout
    with connect_source() as source, connect_warehouse() as warehouse:
        source.autocommit = True
        warehouse.autocommit = True
        while True:
            differences, expected = compare(source, warehouse, args.case_id)
            if not differences:
                paid = sum(row[1] for row in expected.values())
                backlog = sum(
                    row[2] == "paid_awaiting_shipment"
                    for row in expected.values()
                )
                print(
                    f"PASS orders={len(expected)} paid_minor={paid} "
                    f"backlog={backlog} differences=0"
                )
                return
            if time.monotonic() >= deadline:
                print("FAIL reconciliation timeout", file=sys.stderr)
                for difference in differences[:20]:
                    print(difference, file=sys.stderr)
                raise SystemExit(1)
            time.sleep(2)


if __name__ == "__main__":
    main()