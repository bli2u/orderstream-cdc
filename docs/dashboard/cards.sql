-- Total received (EGP) | Number
SELECT COALESCE(SUM(paid_minor), 0) / 100.0 AS total_received_egp
FROM mart.order_status;

-- Paid orders awaiting shipment | Number
SELECT COUNT(*) AS paid_awaiting_shipment
FROM mart.fulfillment_backlog;

-- Daily received (EGP) | Line or Table
SELECT payment_day_utc, paid_minor / 100.0 AS received_egp
FROM mart.daily_payments
ORDER BY payment_day_utc;

-- Oldest paid orders awaiting shipment | Table
SELECT order_id, paid_minor / 100.0 AS amount_egp, paid_at,
       ROUND(EXTRACT(EPOCH FROM waiting_time) / 60.0, 1) AS waiting_minutes
FROM mart.fulfillment_backlog
ORDER BY paid_at ASC;

-- Average payment to shipping (minutes) | Number
SELECT ROUND(
    AVG(EXTRACT(EPOCH FROM shipped_at - paid_at)) / 60.0, 2
) AS avg_payment_to_shipping_minutes
FROM mart.order_status
WHERE status = 'shipped' AND shipped_at >= paid_at;

-- Order tracker | Table; order_id is an optional Text variable
SELECT order_id, order_total_minor / 100.0 AS order_total_egp,
       payment_attempts, paid_minor / 100.0 AS paid_egp,
       paid_at, shipped_at, status
FROM mart.order_status
[[WHERE order_id = {{order_id}}]]
ORDER BY created_at DESC;
