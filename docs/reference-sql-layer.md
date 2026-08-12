# Reference: SQL analytics layer

Three DuckDB queries in `sql/` produce the descriptive analytics. They read a
single registered view named `transactions`, which holds cleaned rows with the 12
columns of `TRANSACTION_COLUMNS`. No query writes anything or creates a table.

Each file has a one-line Python wrapper in `cip.sql_layer.analytics` that reads the
file and returns `con.execute(text).fetchdf()`.

## Setting up a connection

```python
from cip.data.generate import generate_transactions
from cip.data.loader import clean_transactions, get_duckdb_connection

tx = clean_transactions(generate_transactions(n_customers=200, seed=7))
con = get_duckdb_connection(tx)  # registers tx as the view "transactions"
```

To run a query file that is not one of the three:

```python
from pathlib import Path
from cip.sql_layer.analytics import run_sql_file

frame = run_sql_file(con, Path("sql/customer_features.sql"))
```

### Thread setting

DuckDB uses one thread per core by default, and parallel floating-point `sum()`
does not fix its reduction order. Repeat runs of `customer_features.sql` on
identical input differ in the last bits of `monetary` and `avg_order_value`.
Measured on a 12-core machine with 400 synthetic customers: 5 of 5 repeat runs
differed, on about 87 of 333 customers, by up to `1.8e-12`.

```python
con.execute("SET threads TO 1")  # removes the variation entirely
```

That matters because those columns feed K-Means, where a last-bit change can move
a borderline customer to a different cluster. See
[explanation-artifact-contract.md](explanation-artifact-contract.md#what-actually-varies-between-two-identical-runs).

---

## customer_features.sql

RFM features per customer, measured as-of the end of the dataset.

**Wrapper:** `customer_features(con)`, which additionally casts `recency_days`,
`tenure_days`, and `frequency` to `int`.

**Filter:** `quantity > 0 AND NOT is_return`. Returns are excluded here, so these
are purchase-side features.

**Grain:** one row per `customer_id`, ordered by `customer_id`.

| Column | Type | Definition |
|---|---|---|
| `customer_id` | int64 | Source identifier. |
| `recency_days` | int | `date_diff('day', last_order, max(invoice_date))`. |
| `frequency` | int | Count of distinct purchase invoices. |
| `monetary` | float64 | `sum(order_revenue)` across those invoices. |
| `avg_order_value` | float64 | `avg(order_revenue)`. |
| `tenure_days` | int | `date_diff('day', first_order, max(invoice_date))`. |

Two details worth holding onto:

- `recency_days` and `tenure_days` are measured against `max(invoice_date)` over the **whole** `transactions` view, which includes return rows. A dataset whose final row is a return still uses that timestamp as "now".
- `order_revenue` is `sum(line_revenue)`, and `line_revenue` is an alias of `net_revenue`. Because the filter already removed returns, `monetary` here is purchase revenue. It is not the same quantity as `cumulative_net_revenue` in the revenue query, which keeps returns.

An order is a `(customer_id, invoice)` pair, with `order_date` as the earliest line
timestamp on that invoice.

These six columns are the first six of
[`customer_features.parquet`](reference-artifacts.md#customer_featuresparquet), and
the three RFM columns are the segmentation input via `build_rfm`.

The churn model does **not** use this query. `make_churn_dataset` recomputes
features in pandas as-of each snapshot, because a feature measured at the end of
the dataset would leak the future into a model tested earlier. See
[explanation-temporal-evaluation.md](explanation-temporal-evaluation.md).

---

## cohort_retention.sql

The complete cohort-age grid with censoring made explicit.

**Wrapper:** `cohort_retention(con)`.

**Filter:** `quantity > 0 AND NOT is_return`, for both cohort assignment and
activity.

**Grain:** one row per (`cohort_month`, `months_since`), ordered by both. Every
cohort gets every age from 0 to the maximum observed cohort age, including
combinations that have not happened yet.

| Column | Type | Definition |
|---|---|---|
| `cohort_month` | timestamp | `date_trunc('month', min(invoice_date))` per customer. |
| `months_since` | int32 | Cohort age in months, from 0. |
| `active_customers` | Int64 | Distinct purchasers in that cell, `0` when observed with no activity, `NULL` when unobserved. |
| `cohort_size` | int64 | Customers whose first purchase is in `cohort_month`. |
| `is_observed` | bool | `activity_month <= observation_month`. |
| `period_retention_rate` | float64 | `active_customers / cohort_size`, `NULL` when unobserved. |

How the grid is built:

```
parameters      -> observation_month = date_trunc('month', max(invoice_date))
first_purchase  -> customer -> cohort_month
cohort_size     -> cohort_month -> count of customers
ages            -> 0 .. max(cohort age)                      (generate_series)
grid            -> cohort_size CROSS JOIN ages CROSS JOIN parameters
activity        -> observed distinct purchasers per (cohort_month, months_since)
result          -> grid LEFT JOIN activity, with the CASE that nulls unobserved cells
```

The `CASE WHEN g.activity_month <= g.observation_month` wrapper is the whole point:
without it, a `LEFT JOIN` would turn "this month has not happened" into
`active_customers = 0` and a retention rate of 0%. A January cohort has no month-24
value because month 24 is in the future, and that is different from a cohort whose
customers stopped buying.

`months_since = 0` is 100% by construction, because a cohort is defined by
purchasing in that month.

This is **period** retention: activity within each single month. A customer who
buys in months 0 and 3 is counted in both and absent from 1 and 2. It is not
cumulative retention and not a survival curve, so it can rise as well as fall.
Compare cohorts only at ages where both have `is_observed = true`.

---

## cumulative_customer_revenue.sql

Running realised revenue per customer, in order sequence.

**Wrapper:** `cumulative_customer_revenue(con)`.

**Filter:** none. Returns and cancellations are included, so a return reduces the
running total.

**Grain:** one row per (`customer_id`, `invoice`), ordered by `customer_id` then
`order_sequence`.

| Column | Type | Definition |
|---|---|---|
| `customer_id` | int64 | Source identifier. |
| `invoice` | str | |
| `order_date` | timestamp | `min(invoice_date)` on the invoice. |
| `gross_order_revenue` | float64 | `sum(gross_revenue)`, which clips quantity at 0, so returns contribute nothing. |
| `net_order_revenue` | float64 | `sum(net_revenue)`, signed, so returns are negative. |
| `order_sequence` | int64 | `row_number() OVER (PARTITION BY customer_id ORDER BY order_date, invoice)`. |
| `cumulative_net_revenue` | float64 | `sum(net_order_revenue) OVER (... ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)`. |

The window frame is stated explicitly rather than left to the default. With
`ORDER BY` and no frame clause, SQL's default is `RANGE BETWEEN UNBOUNDED
PRECEDING AND CURRENT ROW`, which includes every peer row that ties on the sort
key. Two invoices on the same `order_date` would then both show the combined total.
`ROWS` counts rows, so each order shows the total through itself.

The name says what it is: cumulative revenue already collected. It is not lifetime
value, which would require a forward projection, a margin assumption, and a
discount rate. The definition travels with the number in
`evaluation.json.revenue_definition`.

Because there is no filter, a customer whose returns exceed their purchases has a
negative `cumulative_net_revenue`. Downstream, `prepare_matrix` handles that with
`sign(monetary) * log1p(abs(monetary))` rather than producing `NaN`.

---

## Related

- [Reference: artifacts](reference-artifacts.md) for the files these queries land in.
- [Reference: Python API](reference-python-api.md#cipsql_layeranalytics) for the wrappers.
- [Why evaluation is temporal](explanation-temporal-evaluation.md) for why the churn model bypasses this layer.
