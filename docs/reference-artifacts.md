# Reference: artifacts

Every pipeline run writes 11 files to `--output-dir`. Ten of them are inventoried
with a SHA-256 in `manifest.json`; the eleventh is the manifest itself. Together
they are the only interface between the pipeline and any reader, including the
dashboard.

Column names, dtypes, and row counts below were captured from a real run:
`--data-source synthetic --synthetic-customers 400 --bootstrap-samples 60`,
which cleaned 13,621 lines from 333 identified customers.

| File | Rows in that run | Loaded by `load_bundle`? |
|---|---:|---|
| [`manifest.json`](#manifestjson) | n/a | yes |
| [`evaluation.json`](#evaluationjson) | n/a | yes |
| [`customer_features.parquet`](#customer_featuresparquet) | 333 | yes, as `customers` |
| [`cohort_retention.parquet`](#cohort_retentionparquet) | 1,536 | yes, as `cohorts` |
| [`segment_profile.parquet`](#segment_profileparquet) | 8 | yes, as `segments` |
| [`recommendations.parquet`](#recommendationsparquet) | 2,860 | yes, as `recommendations` |
| [`segment_selection.parquet`](#segment_selectionparquet) | 7 | no |
| [`recommendation_user_metrics.parquet`](#recommendation_user_metricsparquet) | 286 | no |
| [`cumulative_customer_revenue.parquet`](#cumulative_customer_revenueparquet) | 4,431 | no |
| [`churn_model.joblib`](#churn_modeljoblib) | n/a | no |
| [`segment_model.joblib`](#segment_modeljoblib) | n/a | no |

`load_bundle` verifies the checksum of all ten inventoried artifacts, then loads
six. The other four are validated and left on disk for you to read directly.

## Reading a bundle

```python
from cip.artifacts import load_bundle

bundle = load_bundle("data/processed")
print(sorted(bundle))
# ['cohorts', 'customers', 'evaluation', 'manifest', 'recommendations', 'segments']
```

For the four artifacts outside the bundle:

```python
import joblib
import pandas as pd

selection = pd.read_parquet("data/processed/segment_selection.parquet")
per_user = pd.read_parquet("data/processed/recommendation_user_metrics.parquet")
revenue = pd.read_parquet("data/processed/cumulative_customer_revenue.parquet")
churn = joblib.load("data/processed/churn_model.joblib")
```

---

## manifest.json

Seventeen top-level keys. Written last, so its presence means the run finished.

| Field | Type | Notes |
|---|---|---|
| `manifest_schema_version` | str | `"1.0.0"`. |
| `artifact_schema_version` | str | `"1.0.0"`. `load_bundle` refuses a bundle whose value differs from the running code's. |
| `run_id` | str | 16 hex chars. `sha256(sorted-json(configuration) + str(input_sha256))`. |
| `run_timestamp_utc` | str | ISO 8601 with offset. The only field guaranteed to differ between two runs. |
| `data_source` | str | `"synthetic"` or `"uci"`. |
| `is_simulation` | bool | `data_source == "synthetic"`. Drives the dashboard's red banner. |
| `input_path` | str \| null | `null` for synthetic. |
| `input_sha256` | str \| null | Hash of the source file. `null` for synthetic, and also `null` if the path does not exist. |
| `row_count` | int | Rows **after** cleaning. |
| `customer_count` | int | Distinct `customer_id` after cleaning. |
| `date_min`, `date_max` | str | ISO timestamps of the cleaned range. |
| `cleaning_audit` | object | The nine counts below. |
| `configuration` | object | All 14 `RunConfig` fields, with paths as strings. |
| `code_version` | str | `git rev-parse HEAD`, plus `+dirty` when the tree has changes, or `"unavailable"`. |
| `python_hash_seed` | str | `PYTHONHASHSEED` or `"not-set"`. |
| `artifacts` | object | Name to `{"sha256", "bytes"}` for the ten inventoried files. |

### cleaning_audit

| Field | Meaning |
|---|---|
| `input_rows` | Rows read from the source. |
| `output_rows` | Rows kept. |
| `missing_customer_rows` | Excluded: no `customer_id`. |
| `invalid_date_rows` | Excluded: `invoice_date` would not parse. |
| `invalid_price_rows` | Excluded: `price` missing or `<= 0`. |
| `zero_quantity_rows` | Excluded: `quantity` missing or `0`. |
| `duplicate_rows` | Excluded: exact duplicates. |
| `return_rows` | **Kept**: rows where `is_return` is true. |
| `cancellation_rows` | **Kept**: rows on a `C`-prefixed invoice. |

The four exclusion counts are computed on the source before deduplication, so they
can overlap: one row missing both a customer ID and a valid price is counted in
both. `input_rows - output_rows` therefore does not equal their sum.

Example from the reference run:

```json
"cleaning_audit": {
  "input_rows": 13621, "output_rows": 13621,
  "missing_customer_rows": 0, "invalid_date_rows": 0,
  "invalid_price_rows": 0, "zero_quantity_rows": 0,
  "duplicate_rows": 0, "return_rows": 172, "cancellation_rows": 172
}
```

The synthetic generator produces only clean rows, so every exclusion is zero and
every return arrives on a `C` invoice. A real UCI run has non-zero exclusions.

---

## evaluation.json

Eight top-level keys.

| Field | Type | Notes |
|---|---|---|
| `artifact_schema_version` | str | `"1.0.0"`. |
| `is_simulation` | bool | Repeated here so a reader holding only this file still knows. |
| `chosen_k` | int | Selected cluster count. |
| `segmentation` | object | `selected_k` and `selection_rule`. |
| `churn` | object | See below. |
| `recommendation` | object | See below. |
| `retention_definition` | str | `"period retention: purchase activity in each cohort-age month"`. |
| `revenue_definition` | str | `"historical cumulative net transaction revenue; not lifetime value"`. |

The two definition strings exist so a number can never be read without its
definition. The dashboard prints them next to the matching table.

### churn

| Field | Notes |
|---|---|
| `estimand` | `"risk of no purchase in the {horizon_days} days after an as-of snapshot"`. |
| `snapshots` | `train`, `validation`, `test` as ISO timestamps, plus `horizon_days`. |
| `populations` | Row count per role. |
| `candidate` | Full metric block for the calibrated model. |
| `baselines.prevalence` | Same block for a constant equal to the training churn rate. Its `roc_auc` is 0.5 by construction. |
| `baselines.recency_only` | Same block for a model on `recency_days` alone, separately calibrated. |
| `roc_auc_interval` | Customer bootstrap interval for the candidate's ROC-AUC. |
| `recency_only_auc_effect` | Paired bootstrap of candidate minus recency-only ROC-AUC. |
| `locked_policy` | Confusion matrix and cost at the locked threshold. |
| `threshold_selected_on` | `"validation"`. |
| `final_test_used_for_selection` | `false`. |
| `calibration_method` | `"Platt scaling fitted on validation predictions only"`. |

Each metric block holds `roc_auc`, `pr_auc`, `brier_score`, `log_loss`, `ece_10`,
`prevalence`, `calibration_intercept`, `calibration_slope`, and
`calibration_curve` (a list of non-empty bins, each with `bin`, `n`,
`mean_predicted`, `observed_rate`).

`locked_policy` holds `threshold`, `true_positive`, `false_positive`,
`true_negative`, `false_negative`, `contacted`, `contact_fraction`,
`heuristic_cost`, and a `warning` string stating that prioritisation is
non-causal.

`heuristic_cost` is `false_positive * offer_cost + false_negative *
missed_opportunity_cost` in the units of those assumptions. It is not currency.

`contacted` can legitimately be `0`. When risk is concentrated near 1.0, the
capacity constraint can rule out every threshold except `1.0`. Check
`contact_fraction` before reading precision or recall.

### recommendation

| Field | Notes |
|---|---|
| `protocol` | `"per-customer last-basket temporal holdout"`. |
| `k` | Ranking cutoff, `recommendation_k`. |
| `mode` | `"replenishment"` or `"discovery"`. |
| `eligible_customers` | Customers with a held-out basket and training history. |
| `candidate`, `popularity_baseline` | Mean `recall`, `ndcg`, `map` over eligible customers. |
| `paired_effects` | For each of the three metrics: `effect`, `lower`, `upper`, `confidence`, `sampling_unit`, `valid_resamples`. |
| `catalogue_coverage` | Distinct recommended items over catalogue size. |
| `mean_recommended_popularity` | Mean normalised popularity of recommended items. Higher means the recommender leans on head items. |
| `latency_ms` | `median` and `p95` per-customer scoring time. |
| `beats_popularity_on_ndcg` | `true` when the paired NDCG lower bound exceeds zero. |
| `cold_start_policy` | `"popularity fallback"`. |

`latency_ms` is wall-clock and changes on every run, seed or not. Exclude it from
any run-to-run comparison.

---

## customer_features.parquet

One row per identified customer. This is the join point between the SQL feature
layer, the churn model, and segmentation.

| Column | Dtype | Notes |
|---|---|---|
| `customer_id` | `str` | Pseudonymised as `cust_<12 hex>` when `pseudonymise_ids` is true, otherwise the source integer. |
| `recency_days` | `int64` | Days from last purchase to the dataset's last observation. |
| `frequency` | `int64` | Distinct purchase invoices. |
| `monetary` | `float64` | Sum of net order revenue. |
| `avg_order_value` | `float64` | Mean net order revenue. |
| `tenure_days` | `int64` | Days from first purchase to the dataset's last observation. |
| `churn_risk` | `float64` | Calibrated probability at the **test** snapshot. |
| `prioritised` | `int64` | `1` when `churn_risk >= locked threshold`. |
| `segment` | `Int64` | Cluster id, nullable. |

The first six columns come from `sql/customer_features.sql` and are measured
as-of the end of the dataset. `churn_risk` and `prioritised` are measured as-of the
test snapshot, which is 90 days earlier. Rows are a left join, so any customer not
present in the test snapshot has null `churn_risk` and `prioritised`. Do not read
the two groups of columns as a single point in time.

The dashboard looks for a column named `decision` to count flagged customers. No
run writes that name; the column is `prioritised`, so that count never appears.
See [Known gaps](#known-gaps).

---

## cohort_retention.parquet

The full cohort-age grid, one row per (cohort month, age in months), including
combinations that have not happened yet.

| Column | Dtype | Notes |
|---|---|---|
| `cohort_month` | `datetime64[us]` | Month of the customer's first purchase. |
| `months_since` | `int32` | Cohort age, from 0. |
| `active_customers` | `Int64` | Distinct purchasers in that cell. `NULL` when the cell is unobserved. |
| `cohort_size` | `int64` | Customers in the cohort. |
| `is_observed` | `bool` | `false` when the activity month is past the last observed month. |
| `period_retention_rate` | `float64` | `active_customers / cohort_size`. `NULL` when unobserved. |

An observed cell with no activity is `0`, and an unobservable cell is `NULL`. That
distinction is the point of the grid: a young cohort has no month-12 value because
month 12 has not happened, which is not the same as nobody returning.

This is **period** retention, not cumulative or survival retention. A customer who
skips a month and returns is inactive in the skipped month and active again after.

The dashboard checks for a column named `retention_rate` before drawing its
heatmap. The column is `period_retention_rate`, so the heatmap branch never runs
and the raw grid is shown instead. See [Known gaps](#known-gaps).

---

## segment_profile.parquet

One row per cluster.

| Column | Dtype | Notes |
|---|---|---|
| `segment` | `int32` | Cluster id. |
| `size` | `int64` | Members. |
| `recency_days` | `float64` | Cluster mean. |
| `frequency` | `float64` | Cluster mean. |
| `monetary` | `float64` | Cluster mean. |
| `neutral_label` | `str` | `"Cluster {id}"`. |
| `display_label` | `str` | Rule-based description. |
| `label_rule` | `str` | The comparison that produced `display_label`. |
| `label` | `str` | Compatibility column, equal to `neutral_label`. |

`display_label` compares each cluster against the median of the cluster profiles,
so it says how a cluster ranks among the others, not against the customer base.
`label_rule` is stored beside it so the reasoning is auditable. Actions should be
driven by the numeric columns.

---

## segment_selection.parquet

The k-selection evidence, one row per candidate k. Written from `evaluate_k`, so
its columns match that function exactly: `k`, `inertia`, `silhouette`, `gap`,
`gap_se`, `stability_mean_ari`, `stability_min_ari`, `minimum_cluster_fraction`,
`gap_one_se_selected`. Column meanings are in
[reference-python-api.md](reference-python-api.md#evaluate_kx-k_values-seed42-n_ref20-stability_repeats12---dataframe).

This is the artifact to read when you want to know whether the selected k was a
clear choice or a close call. From the reference run:

```
 k    inertia  silhouette      gap   gap_se  stability_mean_ari  minimum_cluster_fraction  gap_one_se_selected
 2 373.960926    0.510173 0.959969 0.040169            1.000000                  0.435435                False
 3 230.455798    0.437485 1.225341 0.037922            0.978331                  0.300300                False
 4 178.951998    0.389261 1.299738 0.023985            1.000000                  0.204204                False
 5 149.344845    0.362761 1.326120 0.022856            0.831892                  0.132132                False
 6 123.610511    0.371871 1.359991 0.030466            0.849362                  0.096096                False
 7 102.887251    0.381210 1.411808 0.027720            0.990215                  0.066066                False
 8  89.278411    0.375394 1.452227 0.020331            0.999003                  0.048048                 True
```

Gap rises monotonically to the top of `k_values`, so the one-SE rule never fires
early and selection lands on the last candidate. Silhouette peaks at k=2. Read a
result like this as "the gap statistic did not identify a stopping point in this
range", not as evidence for eight clusters.

---

## recommendations.parquet

The served list, `k` rows per eligible customer.

| Column | Dtype | Notes |
|---|---|---|
| `customer_id` | `str` | Pseudonymised. |
| `rank` | `int64` | 1-based. |
| `stock_code` | `str` | Recommended item. |
| `description` | `str` | Display name, or `"Unknown product"`. |
| `score` | `float64` | `log1p(quantities) @ similarity`, unbounded above. For fallbacks, normalised popularity in `[0, 1]`. |
| `explanation` | `str` | Either `"Customers who purchased {item} also purchased this item"` or `"Popularity fallback for sparse or cold-start history"`. |
| `is_popularity_fallback` | `bool` | |

Scores from the similarity path and the fallback path are on different scales.
Never sort or threshold across both without checking
`is_popularity_fallback` first.

---

## recommendation_user_metrics.parquet

Per-customer ranking scores, the input to the paired bootstrap. One row per
eligible customer with `customer_id` (pseudonymised) and six float columns:
`candidate_recall`, `candidate_ndcg`, `candidate_map`, `baseline_recall`,
`baseline_ndcg`, `baseline_map`.

Read this file to see the distribution behind the paired effect, for example how
many customers the recommender helped, hurt, or left unchanged.

---

## cumulative_customer_revenue.parquet

Order-level running revenue, one row per (customer, invoice).

| Column | Dtype | Notes |
|---|---|---|
| `customer_id` | `int64` | **Not pseudonymised.** See the warning below. |
| `invoice` | `str` | |
| `order_date` | `datetime64[us]` | Earliest line timestamp on the invoice. |
| `gross_order_revenue` | `float64` | Positive-quantity revenue. |
| `net_order_revenue` | `float64` | Signed revenue, so returns reduce it. |
| `order_sequence` | `int64` | 1-based order index per customer. |
| `cumulative_net_revenue` | `float64` | Running sum of `net_order_revenue`. |

This is historical revenue already earned. It is not lifetime value and carries no
forward projection, discount rate, or margin.

Unlike the other customer-level artifacts, this file is written before the
pseudonymisation step in `cip.pipeline.run`, so it carries source customer IDs
even when `pseudonymise_ids` is `True`. On a real UCI run that means real
identifiers are on disk in a published artifact. Treat the output directory as
sensitive, or drop the column before sharing. See [Known gaps](#known-gaps).

---

## churn_model.joblib

`joblib.load` returns a dict with four keys:

| Key | Value |
|---|---|
| `model` | Fitted `sklearn` `Pipeline` (`StandardScaler` then `LogisticRegression`) over `CHURN_FEATURES`. |
| `calibrator` | Fitted `PlattCalibrator`. |
| `threshold` | The locked decision threshold, chosen on validation. |
| `snapshots` | The snapshot dict, so you can tell what "as-of" means. |

Scoring a new as-of frame takes both stages, in this order:

```python
import joblib
from cip.scoring.churn_model import decide, predict_churn_proba

bundle = joblib.load("data/processed/churn_model.joblib")
raw = predict_churn_proba(bundle["model"], X_new)  # X_new must hold CHURN_FEATURES
risk = bundle["calibrator"].predict(raw)  # calibration is a separate step
flagged = decide(risk, bundle["threshold"])
```

Calling `model.predict_proba` alone returns uncalibrated scores. The threshold was
chosen against calibrated ones, so mixing them silently changes who gets flagged.

Unpickling requires compatible `scikit-learn` and `numpy` versions. These files
are a within-environment convenience, not a portable model format.

---

## segment_model.joblib

A dict with `model` (fitted `KMeans`) and `chosen_k` (int).

To assign a new customer you also need the scaler, and the pipeline does not save
it: `prepare_matrix` fits a `StandardScaler` internally and only returns it when
called with `return_scaler=True`, which the pipeline does not do. Reassigning new
customers means refitting the transform on the same RFM inputs.

---

## Known gaps

Verified against the reference run. Each is a code issue, listed here so the
artifacts are not read as something they are not.

| Gap | Effect |
|---|---|
| `app/dashboard.py` reads `feats["decision"]`; the column is `prioritised`. | The "customers flagged for prioritised outreach" line never renders. |
| `app/dashboard.py` requires a `retention_rate` column; the column is `period_retention_rate`. | The cohort heatmap never renders; the raw grid is shown. |
| `cumulative_customer_revenue.parquet` is written before pseudonymisation. | Source customer IDs are published even when `pseudonymise_ids` is `True`. |
| The dashboard caption cites a stability gate of "mean ARI >= 0.75" for labels. | `recommend_k` uses `0.80`, and `segment_profile` fills `display_label` unconditionally. |
| `prepare_matrix`'s scaler is never persisted. | `segment_model.joblib` cannot assign new customers on its own. |
| `cip.__version__` is `0.1.0`; `pyproject.toml` says `1.0.0`. | Two answers to "what version produced this?". The manifest's `code_version` is the reliable one. |

## Related

- [Why artifacts are checksummed and the dashboard never refits](explanation-artifact-contract.md)
- [Reference: Python API](reference-python-api.md)
- [Reference: SQL layer](reference-sql-layer.md)
- [How to monitor drift after deployment](howto-monitor-drift-after-deployment.md)
