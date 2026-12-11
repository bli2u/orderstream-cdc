CREATE OR REPLACE VIEW mart.order_status AS
WITH payment_rollup AS (
    SELECT
        order_id,
        count(*)::INTEGER AS payment_attempts,
        coalesce(
            sum(amount_minor) FILTER (WHERE status = 'succeeded'), 0
        )::BIGINT AS paid_minor,
        max(paid_at) FILTER (WHERE status = 'succeeded') AS paid_at
    FROM stg.payments_current
    WHERE NOT is_deleted
    GROUP BY order_id
),
shipment_rollup AS (
    SELECT order_id, min(shipped_at) AS shipped_at
    FROM stg.shipments_current
    WHERE NOT is_deleted
    GROUP BY order_id
)
SELECT
    o.order_id,
    o.order_total_minor,
    o.currency,
    o.created_at,
    coalesce(p.payment_attempts, 0) AS payment_attempts,
    coalesce(p.paid_minor, 0) AS paid_minor,
    p.paid_at,
    s.shipped_at,
    CASE
        WHEN p.paid_at IS NOT NULL AND s.shipped_at IS NOT NULL
            THEN 'shipped'
        WHEN p.paid_at IS NOT NULL
            THEN 'paid_awaiting_shipment'
        ELSE 'awaiting_payment'
    END AS status
FROM stg.orders_current AS o
LEFT JOIN payment_rollup AS p ON p.order_id = o.order_id
LEFT JOIN shipment_rollup AS s ON s.order_id = o.order_id
WHERE NOT o.is_deleted;

CREATE OR REPLACE VIEW mart.daily_payments AS
SELECT
    (paid_at AT TIME ZONE 'UTC')::DATE AS payment_day_utc,
    count(*)::BIGINT AS paid_orders,
    sum(paid_minor)::BIGINT AS paid_minor
FROM mart.order_status
WHERE paid_at IS NOT NULL
GROUP BY (paid_at AT TIME ZONE 'UTC')::DATE;

CREATE OR REPLACE VIEW mart.fulfillment_backlog AS
SELECT
    order_id,
    order_total_minor,
    paid_minor,
    currency,
    paid_at,
    now() - paid_at AS waiting_time
FROM mart.order_status
WHERE status = 'paid_awaiting_shipment';
