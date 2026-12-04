CREATE OR REPLACE VIEW serving.orders_agent AS
SELECT o.order_id, c.region, o.status AS order_status, o.amount_vnd,
       CASE WHEN c.email IS NULL OR strpos(c.email, '@') < 2 THEN NULL
            ELSE substr(c.email, 1, 1) || '***@' || split_part(c.email, '@', 2) END AS masked_email,
       o.delivery_note AS delivery_note
FROM silver.orders o
JOIN customers c USING (customer_id)
