import argparse
import os

import psycopg


def connect():
    return psycopg.connect(
        host=os.environ.get("SOURCE_HOST", "source-db"),
        dbname=os.environ["SOURCE_DB"],
        user=os.environ["SOURCE_USER"],
        password=os.environ["SOURCE_PASSWORD"],
    )


def create_order(conn, order_id, amount_minor):
    if amount_minor <= 0:
        raise ValueError("Order amount must be positive")
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO public.orders (order_id, order_total_minor)
            VALUES (%s, %s)
            ON CONFLICT (order_id) DO NOTHING
            """,
            (order_id, amount_minor),
        )
        cur.execute(
            "SELECT order_total_minor FROM public.orders WHERE order_id = %s",
            (order_id,),
        )
        actual = cur.fetchone()[0]
        if actual != amount_minor:
            raise ValueError(f"{order_id}: existing amount is {actual}, expected {amount_minor}")


def pay(conn, order_id, payment_id, status):
    if status not in {"pending", "failed", "succeeded"}:
        raise ValueError("Invalid payment status")
    with conn.cursor() as cur:
        cur.execute(
            "SELECT order_total_minor FROM public.orders WHERE order_id = %s",
            (order_id,),
        )
        row = cur.fetchone()
        if row is None:
            raise ValueError(f"Unknown order: {order_id}")
        amount_minor = row[0]
        cur.execute(
            """
            INSERT INTO public.payments
                (payment_id, order_id, amount_minor, status, paid_at)
            VALUES
                (%s, %s, %s, %s,
                 CASE WHEN %s = 'succeeded' THEN now() ELSE NULL END)
            ON CONFLICT (payment_id) DO NOTHING
            """,
            (payment_id, order_id, amount_minor, status, status),
        )
        cur.execute(
            """
            SELECT order_id, amount_minor, status
            FROM public.payments WHERE payment_id = %s
            """,
            (payment_id,),
        )
        actual = cur.fetchone()
        if actual != (order_id, amount_minor, status):
            raise ValueError(f"{payment_id}: existing payment has different values")


def ship(conn, order_id):
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT EXISTS (
                SELECT 1 FROM public.payments
                WHERE order_id = %s AND status = 'succeeded'
            )
            """,
            (order_id,),
        )
        if not cur.fetchone()[0]:
            raise ValueError(f"{order_id}: cannot ship before successful payment")
        shipment_id = f"{order_id}-S1"
        cur.execute(
            """
            INSERT INTO public.shipments (shipment_id, order_id)
            VALUES (%s, %s)
            ON CONFLICT (order_id) DO NOTHING
            """,
            (shipment_id, order_id),
        )
        cur.execute(
            "SELECT shipment_id FROM public.shipments WHERE order_id = %s",
            (order_id,),
        )
        if cur.fetchone()[0] != shipment_id:
            raise ValueError(f"{order_id}: existing shipment has a different ID")


def fixture(conn, case_id):
    if not case_id or not case_id.replace("-", "").isalnum():
        raise ValueError("case-id must contain letters, digits or hyphens")
    a, b, c = (f"{case_id}-{suffix}" for suffix in ("A", "B", "C"))
    create_order(conn, a, 50000)
    create_order(conn, b, 20000)
    create_order(conn, c, 10000)
    pay(conn, a, f"{a}-P1", "failed")
    pay(conn, a, f"{a}-P2", "succeeded")
    pay(conn, b, f"{b}-P1", "succeeded")
    pay(conn, c, f"{c}-P1", "failed")
    ship(conn, a)


def batch(conn, orders, seed, run_id):
    import random

    if orders < 1:
        raise ValueError("--orders must be positive")
    if not run_id or not run_id.replace("-", "").isalnum():
        raise ValueError("run-id must contain letters, digits or hyphens")

    rng = random.Random(seed)
    for number in range(1, orders + 1):
        order_id = f"{run_id}-{number:06d}"
        amount_minor = rng.randint(100, 10000) * 100
        create_order(conn, order_id, amount_minor)

        # Deterministic mix of unpaid, paid, and shipped orders.
        outcome = number % 3
        if outcome == 0:
            pay(conn, order_id, f"{order_id}-P1", "failed")
        else:
            pay(conn, order_id, f"{order_id}-P1", "succeeded")
            if outcome == 2:
                ship(conn, order_id)

def main():
    parser = argparse.ArgumentParser(description="OrderStream store simulator")
    commands = parser.add_subparsers(dest="command", required=True)

    fixture_cmd = commands.add_parser("fixture")
    fixture_cmd.add_argument("--case-id", required=True)

    order_cmd = commands.add_parser("create-order")
    order_cmd.add_argument("--order-id", required=True)
    order_cmd.add_argument("--amount-minor", required=True, type=int)

    pay_cmd = commands.add_parser("pay")
    pay_cmd.add_argument("--order-id", required=True)
    pay_cmd.add_argument("--payment-id", required=True)
    pay_cmd.add_argument(
        "--status", required=True, choices=["pending", "failed", "succeeded"]
    )

    ship_cmd = commands.add_parser("ship")
    ship_cmd.add_argument("--order-id", required=True)

    batch_cmd = commands.add_parser("batch")
    batch_cmd.add_argument("--orders", required=True, type=int)
    batch_cmd.add_argument("--seed", required=True, type=int)
    batch_cmd.add_argument("--run-id", required=True)

    args = parser.parse_args()
    with connect() as conn:
        if args.command == "fixture":
            fixture(conn, args.case_id)
        elif args.command == "batch":
            batch(conn, args.orders, args.seed, args.run_id)
        elif args.command == "create-order":
            create_order(conn, args.order_id, args.amount_minor)
        elif args.command == "pay":
            pay(conn, args.order_id, args.payment_id, args.status)
        else:
            ship(conn, args.order_id)
    print(f"{args.command}: completed")


if __name__ == "__main__":
    main()