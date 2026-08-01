WITH first_purchase AS (
    SELECT customer_id, date_trunc('month', min(invoice_date)) AS cohort_month
    FROM transactions
    GROUP BY customer_id
),
activity AS (
    SELECT DISTINCT customer_id, date_trunc('month', invoice_date) AS activity_month
    FROM transactions
),
joined AS (
    SELECT f.cohort_month,
           a.customer_id,
           date_diff('month', f.cohort_month, a.activity_month) AS months_since
    FROM first_purchase f
    JOIN activity a ON f.customer_id = a.customer_id
),
cohort_size AS (
    SELECT cohort_month, count(*) AS cohort_size
    FROM first_purchase
    GROUP BY cohort_month
)
SELECT j.cohort_month,
       j.months_since,
       count(DISTINCT j.customer_id) AS active_customers,
       cs.cohort_size,
       count(DISTINCT j.customer_id) * 1.0 / cs.cohort_size AS retention_rate
FROM joined j
JOIN cohort_size cs ON j.cohort_month = cs.cohort_month
GROUP BY j.cohort_month, j.months_since, cs.cohort_size
ORDER BY j.cohort_month, j.months_since;
