WITH parameters AS (
    SELECT date_trunc('month', max(invoice_date)) AS observation_month
    FROM transactions
),
first_purchase AS (
    SELECT customer_id, date_trunc('month', min(invoice_date)) AS cohort_month
    FROM transactions
    WHERE quantity > 0 AND NOT is_return
    GROUP BY customer_id
),
cohort_size AS (
    SELECT cohort_month, count(*) AS cohort_size
    FROM first_purchase
    GROUP BY cohort_month
),
ages AS (
    SELECT unnest(generate_series(
        0,
        (SELECT max(date_diff('month', cohort_month, observation_month)) FROM first_purchase, parameters)
    ))::INTEGER AS months_since
),
grid AS (
    SELECT cs.cohort_month, a.months_since, cs.cohort_size,
           cs.cohort_month + a.months_since * INTERVAL '1 month' AS activity_month,
           p.observation_month
    FROM cohort_size cs CROSS JOIN ages a CROSS JOIN parameters p
),
activity AS (
    SELECT f.cohort_month,
           date_diff('month', f.cohort_month, date_trunc('month', t.invoice_date))::INTEGER AS months_since,
           count(DISTINCT t.customer_id) AS active_customers
    FROM first_purchase f
    JOIN transactions t USING (customer_id)
    WHERE t.quantity > 0 AND NOT t.is_return
    GROUP BY f.cohort_month, months_since
)
SELECT g.cohort_month,
       g.months_since,
       CASE WHEN g.activity_month <= g.observation_month THEN coalesce(a.active_customers, 0) END AS active_customers,
       g.cohort_size,
       g.activity_month <= g.observation_month AS is_observed,
       CASE WHEN g.activity_month <= g.observation_month
            THEN coalesce(a.active_customers, 0) * 1.0 / g.cohort_size END AS period_retention_rate
FROM grid g
LEFT JOIN activity a USING (cohort_month, months_since)
ORDER BY g.cohort_month, g.months_since;
