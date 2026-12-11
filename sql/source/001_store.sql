CREATE TABLE IF NOT EXISTS public.orders (
    order_id TEXT PRIMARY KEY,
    order_total_minor BIGINT NOT NULL CHECK (order_total_minor > 0),
    currency CHAR(3) NOT NULL DEFAULT 'EGP' CHECK (currency = 'EGP'),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.payments (
    payment_id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL REFERENCES public.orders(order_id),
    amount_minor BIGINT NOT NULL CHECK (amount_minor > 0),
    status TEXT NOT NULL CHECK (status IN ('pending', 'failed', 'succeeded')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    paid_at TIMESTAMPTZ,
    CONSTRAINT successful_payment_has_paid_at
        CHECK (
            (status = 'succeeded' AND paid_at IS NOT NULL)
            OR (status <> 'succeeded' AND paid_at IS NULL)
        )
);

CREATE UNIQUE INDEX IF NOT EXISTS one_successful_payment_per_order
    ON public.payments(order_id)
    WHERE status = 'succeeded';

CREATE INDEX IF NOT EXISTS payments_order_id_idx
    ON public.payments(order_id);

CREATE TABLE IF NOT EXISTS public.shipments (
    shipment_id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL UNIQUE REFERENCES public.orders(order_id),
    shipped_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_publication WHERE pubname = 'store_publication'
    ) THEN
        CREATE PUBLICATION store_publication
            FOR TABLE public.orders, public.payments, public.shipments;
    END IF;
END
$$;
