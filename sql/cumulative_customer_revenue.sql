WITH order_revenue AS (
    SELECT customer_id, invoice, min(invoice_date) AS order_date,
           sum(gross_revenue) AS gross_order_revenue,
           sum(net_revenue) AS net_order_revenue
    FROM transactions
    GROUP BY customer_id, invoice
)
SELECT customer_id, invoice, order_date, gross_order_revenue, net_order_revenue,
       row_number() OVER (PARTITION BY customer_id ORDER BY order_date, invoice) AS order_sequence,
       sum(net_order_revenue) OVER (
           PARTITION BY customer_id ORDER BY order_date, invoice
           ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
       ) AS cumulative_net_revenue
FROM order_revenue
ORDER BY customer_id, order_sequence;
