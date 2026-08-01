WITH order_rev AS (
    SELECT customer_id,
           invoice,
           min(invoice_date) AS order_date,
           sum(line_revenue) AS order_revenue
    FROM transactions
    GROUP BY customer_id, invoice
)
SELECT customer_id,
       invoice,
       order_date,
       order_revenue,
       row_number() OVER (PARTITION BY customer_id ORDER BY order_date, invoice) AS order_seq,
       sum(order_revenue) OVER (
           PARTITION BY customer_id ORDER BY order_date, invoice
           ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
       ) AS cumulative_revenue
FROM order_rev
ORDER BY customer_id, order_seq;
