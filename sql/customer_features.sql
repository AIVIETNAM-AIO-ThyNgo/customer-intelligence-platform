WITH orders AS (
    SELECT customer_id,
           invoice,
           min(invoice_date) AS order_date,
           sum(line_revenue) AS order_revenue
    FROM transactions
    WHERE quantity > 0 AND NOT is_return
    GROUP BY customer_id, invoice
),
agg AS (
    SELECT customer_id,
           max(order_date) AS last_order,
           min(order_date) AS first_order,
           count(*)        AS frequency,
       sum(order_revenue) AS monetary,
           avg(order_revenue) AS avg_order_value
    FROM orders
    GROUP BY customer_id
)
SELECT customer_id,
       date_diff('day', last_order, (SELECT max(invoice_date) FROM transactions)) AS recency_days,
       frequency,
       monetary,
       avg_order_value,
       date_diff('day', first_order, (SELECT max(invoice_date) FROM transactions)) AS tenure_days
FROM agg
ORDER BY customer_id;
