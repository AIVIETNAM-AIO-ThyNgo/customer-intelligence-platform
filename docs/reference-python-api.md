# Reference: Python API

Every public function in the `cip` package, grouped by module. The package lives
under `src/`, so import it with `src` on the path:

```bash
PYTHONPATH=src uv run python
```

Modules are listed in pipeline order: configuration, data, SQL analytics,
segmentation, churn scoring, recommendation, statistics, then artifacts,
provenance, and monitoring.

`cip.__version__` reports `"0.1.0"`. The distribution version in `pyproject.toml`
is `1.0.0`. The two are not kept in sync; prefer the distribution version.

---

## cip.config

Documented in full in [reference-cli.md](reference-cli.md#runconfig): the frozen
dataclass `RunConfig` (14 fields, `validate()`, `to_dict()`), the path constants
`PROJECT_ROOT`, `DATA_DIR`, `RAW_DIR`, `PROCESSED_DIR`, `SQL_DIR`, the constant
`RANDOM_SEED = 42`, and the type aliases `DataSource` and `RecommendationMode`.

---

## cip.pipeline

### `run(output_dir=None, transactions=None, k_values=range(2, 9), config=None) -> dict`

Executes the whole pipeline and writes 11 files to the output directory.

| Parameter | Type | Default | Notes |
|---|---|---|---|
| `output_dir` | `Path \| str \| None` | `None` | Overrides `config.output_dir` when both are given. |
| `transactions` | `DataFrame \| None` | `None` | Injects an already-cleaned transaction frame and skips loading. Intended for tests. The cleaning audit is then synthesised with zeros for every exclusion count. |
| `k_values` | iterable of int | `range(2, 9)` | Candidate cluster counts. `evaluate_k` skips any `k < 2` or `k >= len(X)`. |
| `config` | `RunConfig \| None` | `None` | A default `RunConfig` is built when omitted. |

Returns `{"manifest": dict, "evaluation": dict}`, the same content written to
`manifest.json` and `evaluation.json`.

Note the range default: `range(2, 9)` tests k from 2 to 8 inclusive. If the gap
statistic keeps rising to the top of that range, the selected k lands on the
boundary. That happens on small synthetic runs, where the choice is an artifact of
the search range rather than evidence for eight clusters.

```python
from pathlib import Path
from cip.config import RunConfig
from cip.pipeline import run

result = run(
    config=RunConfig(
        data_source="synthetic",
        output_dir=Path("/tmp/cip_demo"),
        synthetic_customers=400,
        bootstrap_samples=60,
    )
)
print(result["manifest"]["run_id"], result["evaluation"]["chosen_k"])
```

The only private helpers are `_policy_metrics`, which turns a threshold into a
confusion matrix plus a heuristic cost and the non-causal warning, and
`_churn_evaluation`, which owns the whole train/calibrate/lock/test sequence.

---

## cip.data.contracts

The canonical transaction schema and the cleaning policy.

| Name | Value |
|---|---|
| `RAW_COLUMNS` | `("invoice", "stock_code", "description", "quantity", "invoice_date", "price", "customer_id", "country")` |
| `TRANSACTION_COLUMNS` | `RAW_COLUMNS` plus `("is_return", "gross_revenue", "net_revenue", "line_revenue")` |

### `class DataContractError(ValueError)`

Raised when source data cannot satisfy the contract.

### `class CleaningAudit`

Frozen dataclass with nine integer counts: `input_rows`, `output_rows`,
`missing_customer_rows`, `invalid_date_rows`, `invalid_price_rows`,
`zero_quantity_rows`, `duplicate_rows`, `return_rows`, `cancellation_rows`.
`to_dict()` returns them as a plain dict for the manifest.

`return_rows` and `cancellation_rows` count rows that were **kept**. The other
counts are exclusions.

### `validate_raw_schema(frame) -> None`

Raises `DataContractError` listing every missing column, sorted. Does not check
dtypes.

### `clean_transactions(frame) -> tuple[DataFrame, CleaningAudit]`

Applies the documented policy in one pass:

1. Excludes rows with a missing `customer_id`, an unparseable `invoice_date`, a non-numeric or non-positive `price`, or a zero/non-numeric `quantity`.
2. Drops exact duplicate rows.
3. Raises `DataContractError` if any surviving `customer_id` is non-numeric, then casts to `int64`.
4. Fills `invoice`, `stock_code`, `description`, and `country` nulls with `"Unknown"` and strips whitespace.
5. Flags `is_return` when `quantity < 0` **or** the invoice starts with `C`.
6. Flips the sign of positive quantities on `C` invoices, so a cancellation is always negative.
7. Computes `gross_revenue` as `clip(quantity, lower=0) * price`, `net_revenue` as `quantity * price`, and `line_revenue` as an alias of `net_revenue`.
8. Sorts by `invoice_date`, `invoice`, `stock_code` with a stable sort and resets the index.

Raises `DataContractError` if no rows survive. Returns cleaned data restricted to
`TRANSACTION_COLUMNS`.

Returns are kept, not dropped. They stay visible as signed revenue. Return lines
are not matched back to their originating order lines, so this is not invoice-level
return reconciliation.

---

## cip.data.loader

### `load_transactions(source, *, path=None, synthetic_customers=2000, seed=42) -> tuple[DataFrame, CleaningAudit]`

Loads one explicitly named source and cleans it. `source` must be `"synthetic"`
or `"uci"`; anything else raises `ValueError`. Passing `path` with `"synthetic"`
raises, and omitting it with `"uci"` raises. There is no fallback between sources.

Source column names are renamed before cleaning, so both Online Retail I and II
headers work: `Invoice`/`InvoiceNo` to `invoice`, `Price`/`UnitPrice` to `price`,
`Customer ID`/`CustomerID` to `customer_id`, and so on.

For `.xlsx` and `.xls` inputs every sheet is read and concatenated, which is how
the two-sheet Online Retail II workbook becomes one frame. `.csv` is read
directly. Any other suffix raises `ValueError`.

### `clean_transactions(frame) -> DataFrame`

Compatibility wrapper that returns only the cleaned frame, discarding the audit.
Prefer `cip.data.contracts.clean_transactions` when you want the counts.

### `get_duckdb_connection(transactions) -> duckdb.DuckDBPyConnection`

Opens an in-memory DuckDB database and registers the frame as the view
`transactions`. Every `.sql` file in `sql/` reads from that name. The caller owns
the connection and should close it.

DuckDB defaults to one thread per core. Parallel floating-point aggregation makes
`sum()` results vary in the last bits between runs, which is the main reason a
run is not byte-reproducible. `con.execute("SET threads TO 1")` removes that
variation. See [explanation-artifact-contract.md](explanation-artifact-contract.md#what-actually-varies-between-two-identical-runs).

---

## cip.data.generate

### `generate_transactions(n_customers=2000, seed=42) -> DataFrame`

Simulates a retailer with 72 products across 6 categories over 2022-01-01 to
2025-12-31, returning the eight raw columns. Raises `ValueError` if
`n_customers < 1`.

Each customer draws a latent segment from a 4-way mix, which sets an order rate
and a dropout hazard; a signup day in the first 55% of the window; a country; two
preferred categories weighted 0.60 and 0.20 against 0.04 for the rest; and a
lognormal engagement multiplier. Inter-order waits are exponential with a 1.55x
multiplier in November and December. The dropout hazard is applied once per
interval as `1 - exp(-hazard * wait)`, not once per day of tenure. About 4.5% of
baskets generate a partial return 2 to 30 days later on a `C`-prefixed invoice.

Churn emerges from the latent hazard rather than being assigned and then written
into the features, so a churn model has to recover it from behaviour. Category
preference creates recoverable next-basket structure for the recommender.

Deterministic for a fixed `seed`. Simulated output is for tests and
demonstrations. It never supports a claim about real customers.

---

## cip.sql_layer.analytics

Thin Python wrappers over the three files in `sql/`. Each takes a DuckDB
connection with `transactions` registered and returns a DataFrame. Output columns
are documented in [reference-sql-layer.md](reference-sql-layer.md).

| Function | Query file |
|---|---|
| `run_sql_file(con, path)` | any path you pass |
| `cohort_retention(con)` | `sql/cohort_retention.sql` |
| `customer_features(con)` | `sql/customer_features.sql` |
| `cumulative_customer_revenue(con)` | `sql/cumulative_customer_revenue.sql` |

`customer_features` additionally casts `recency_days`, `tenure_days`, and
`frequency` to `int`.

```python
from cip.data.generate import generate_transactions
from cip.data.loader import clean_transactions, get_duckdb_connection
from cip.sql_layer.analytics import customer_features

tx = clean_transactions(generate_transactions(n_customers=200, seed=7))
con = get_duckdb_connection(tx)
features = customer_features(con)
con.close()
print(list(features.columns))
# ['customer_id', 'recency_days', 'frequency', 'monetary', 'avg_order_value', 'tenure_days']
```

---

## cip.segmentation.kmeans_segments

`RFM_COLUMNS = ["recency_days", "frequency", "monetary"]`.

### `build_rfm(features) -> DataFrame`

Indexes by `customer_id` and keeps the three RFM columns.

### `prepare_matrix(rfm, return_scaler=False)`

Log-transforms and standardises. `frequency` becomes `log1p(clip(frequency, 0))`.
`monetary` becomes `sign(monetary) * log1p(abs(monetary))`, so negative net
revenue from returns survives the transform instead of producing `NaN`.
`recency_days` is left untransformed. A `StandardScaler` is then fitted.

Returns the matrix, or `(matrix, scaler)` when `return_scaler=True`.

### `evaluate_k(X, k_values, seed=42, n_ref=20, stability_repeats=12) -> DataFrame`

Scores every candidate k. Skips `k < 2` and `k >= len(X)`, and raises `ValueError`
if that leaves nothing. One row per k, sorted by k, with columns:

| Column | Meaning |
|---|---|
| `k` | Cluster count. |
| `inertia` | Within-cluster sum of squares from a `n_init=20` fit. |
| `silhouette` | Mean silhouette score on `X`. |
| `gap` | `mean(log inertia of n_ref uniform reference sets) - log(inertia)`. |
| `gap_se` | `std(reference log inertias, ddof=1) * sqrt(1 + 1/n_ref)`. `NaN` when `n_ref <= 1`. |
| `stability_mean_ari` | Mean adjusted Rand index between a reference fit and `stability_repeats` reseeded fits. |
| `stability_min_ari` | Worst of those ARI values. |
| `minimum_cluster_fraction` | Size of the smallest cluster over `len(X)`. |
| `gap_one_se_selected` | `True` on the first k where `gap[k] >= gap[k+1] - gap_se[k+1]`. If no k qualifies, `True` on the row with the largest gap. |

Reference sets are drawn uniformly over each feature's observed min/max range,
which is the box-uniform null, not a PCA-aligned one.

Note the pipeline passes `n_ref=12` and `stability_repeats=8`, not these defaults.

### `recommend_k(scores, minimum_stability=0.80, minimum_cluster_fraction=0.03) -> int`

Filters to rows meeting both thresholds; if that is empty, falls back to all rows
and the thresholds stop binding. Among survivors, returns the smallest k flagged
by `gap_one_se_selected`, or the k with the highest silhouette when nothing is
flagged.

### `fit_segments(X, k, seed=42) -> tuple[KMeans, ndarray]`

Fits with `n_init=20` and returns the model and its labels.

### `segment_profile(rfm, labels) -> DataFrame`

One row per cluster with `size` plus the mean of each RFM column, then:

| Column | Meaning |
|---|---|
| `neutral_label` | `"Cluster {id}"`. |
| `display_label` | A rule-based description such as `"Recent / frequent / high value"`. |
| `label_rule` | The literal comparison that produced the label, for example `"recency ≤ median; frequency ≥ median; monetary ≥ median"`. |
| `label` | Compatibility column, equal to `neutral_label`. |

Labels compare each cluster against the median **of the cluster profiles**, not
of the customer population. With few clusters those medians move easily, so treat
`display_label` as a reading aid and drive any action from the evidence columns.

`segment_profile` always fills `display_label`. It does not gate labelling on
stability; `recommend_k` is where the stability threshold applies.

---

## cip.scoring.churn_model

`CHURN_FEATURES` lists the eight model inputs in order: `recency_days`,
`frequency`, `monetary`, `avg_order_value`, `tenure_days`, `return_rate`,
`purchase_days_90`, `purchase_days_180`.

### `class TemporalSnapshots`

Frozen dataclass of `train`, `validation`, `test` (all `Timestamp`) and
`horizon_days`. `to_dict()` returns ISO strings plus the horizon.

### `class PlattCalibrator`

Logistic recalibration on the logit of an existing score.

- `fit(probability, target) -> PlattCalibrator` fits `LogisticRegression(C=1e6, max_iter=1000)` on `logit(clip(p, 1e-6, 1-1e-6))`. If `target` has fewer than two classes it stores `None` and becomes a pass-through instead of raising.
- `predict(probability) -> ndarray` returns calibrated probabilities, or the input unchanged when unfitted.

### `choose_temporal_snapshots(transactions, *, horizon_days=90, spacing_days=120) -> TemporalSnapshots`

Places three snapshots backwards from the last observation: `test = max - horizon`,
`validation = test - spacing`, `train = validation - spacing`. Raises `ValueError`
if fewer than 180 days of history precede the train snapshot.

### `make_churn_dataset(transactions, cutoff, horizon_days=90, minimum_history_days=30) -> tuple[DataFrame, Series]`

Builds as-of features and a forward label. Raises `ValueError` if the horizon
extends past the last observation, or if no purchase history precedes the cutoff.

Features use only purchase rows strictly before `cutoff` (`is_return` excluded).
Orders are grouped by `(customer_id, invoice)`. `return_rate` is the one feature
computed over all pre-cutoff rows including returns, as
`return lines / total lines` with the denominator clipped at 1. Customers with
tenure below `minimum_history_days` are dropped.

The label is `1` when the customer has **no** purchase in
`[cutoff, cutoff + horizon_days)`. Returns do not count as activity.

Returns `(X, y)` indexed by `customer_id`, with `X` restricted to
`CHURN_FEATURES` as floats.

### `build_pipeline(seed=42, features=None) -> Pipeline`

`StandardScaler` then `LogisticRegression(max_iter=1000, random_state=seed,
class_weight=None)`. The `features` argument is accepted and discarded.

### `train_churn_model(X, y, seed=42) -> Pipeline`

Fits `build_pipeline`. Raises `ValueError` when `y` has fewer than two classes.

### `predict_churn_proba(model, X) -> ndarray`

Positive-class column of `predict_proba`.

### `threshold_sweep(y_true, proba, cost_fp, cost_fn, capacity_fraction=1.0) -> DataFrame`

100 rows over `np.linspace(0.01, 1.00, 100)`, each with `threshold`,
`expected_cost` (`cost_fp * fp + cost_fn * fn`), `precision`, `recall`,
`contacted`, `contact_fraction`, and `within_capacity`
(`contacted <= ceil(len(y) * capacity_fraction)`).

### `choose_threshold(sweep) -> float`

Restricts to `within_capacity` rows, falling back to all rows if none qualify,
then takes the lowest `expected_cost`, breaking ties toward the **higher**
threshold.

When predicted risk is concentrated near 1.0, every threshold below the top can
exceed capacity, leaving only `threshold = 1.0`, which contacts nobody. That is a
real outcome of the rule, not a failure, and it is worth checking before you read
the policy metrics. See [How to tune the contact policy](howto-tune-the-contact-policy.md).

### `decide(proba, threshold) -> ndarray`

`(proba >= threshold).astype(int)`.

---

## cip.action.recommender

### Data classes

**`UserItemData`** holds `matrix` (customers by items, summed quantities),
`customer_ids`, `stock_codes`, `descriptions` (stock code to description), and
`popularity` (per item, the count of customers who bought it at least once).

**`Recommendation`** is frozen: `stock_code`, `description`, `score`,
`explanation`, `is_popularity_fallback` (default `False`). `to_dict()` returns all
five.

**`TemporalRecommendationSplit`** is frozen: `train` (DataFrame),
`test_baskets` (customer to set of stock codes), `eligible_customers` (sorted
list), `cutoff_by_customer` (customer to the held-out basket's timestamp).

### `temporal_last_basket_split(transactions, minimum_baskets=2) -> TemporalRecommendationSplit`

Keeps rows with `quantity > 0` and `is_return` false. A customer is eligible with
at least `minimum_baskets` distinct invoices. Each eligible customer's latest
invoice by `(invoice_date, invoice)` is held out; everything else is training.
Eligibility is then narrowed to customers who have both a held-out basket and at
least one training row.

Held-out invoices are removed for **all** customers, so no customer's future
basket informs another customer's item similarities.

### `build_user_item(transactions) -> UserItemData`

Pivots to a customer-by-item quantity matrix with `fill_value=0`.

### `fit_item_similarity(data) -> ndarray`

Binarises the matrix, takes item-item cosine similarity, and zeroes the diagonal.
Values are bounded in `[0, 1]`.

### `recommend(data, similarity, customer_id, n=5, mode="replenishment") -> list[Recommendation]`

Unknown customers, and known customers with an empty row, get popularity
recommendations. Otherwise the score vector is `log1p(user row) @ similarity`.
In `discovery` mode owned items are set to `-inf`. Any mode other than the two
supported values raises `ValueError`.

Items are taken in descending score, skipping non-finite and non-positive scores.
Each recommendation's `explanation` names the owned item with the highest
similarity to it. If fewer than `n` items qualify, popularity recommendations top
up the list without duplicating stock codes.

In `replenishment` mode the top-up ignores owned items, so an already-purchased
item can appear as a fallback.

### `popularity_recommend(data, customer_id, n=5, mode="replenishment") -> list[str]`

The baseline. Returns the `n` most popular stock codes, excluding owned items only
in `discovery` mode.

### `evaluate_recommender(split, *, k=5, mode="replenishment", n_boot=1000, seed=42) -> tuple[dict, DataFrame, list[dict]]`

Scores candidate and baseline for every eligible customer and returns
`(report, user_metrics, recommendation_rows)`. Raises `ValueError` when no
customer is eligible.

Recall is `hits / len(relevant)`. NDCG uses `1/log2(rank+1)` discounts against an
ideal of `min(len(relevant), k)` hits. Average precision divides by
`min(len(relevant), k)`.

The report contains `protocol`, `k`, `mode`, `eligible_customers`, `candidate` and
`popularity_baseline` (each with `recall`, `ndcg`, `map`), `paired_effects` for all
three metrics, `catalogue_coverage`, `mean_recommended_popularity`, `latency_ms`
(`median` and `p95`), `beats_popularity_on_ndcg` (true when the paired NDCG
interval's lower bound is above zero), and `cold_start_policy`.

The default `k=5` differs from the pipeline, which passes
`config.recommendation_k = 10`.

`latency_ms` is a wall-clock measurement, so it differs on every run even with a
fixed seed.

### `fit_item_neighbors(data, metric="cosine", n_neighbors=20) -> ndarray`

Compatibility alias for `fit_item_similarity`. `n_neighbors` is discarded and any
metric other than `"cosine"` raises `ValueError`, because scores are defined as
bounded similarities.

---

## cip.evaluation.stats

### `expected_calibration_error(y_true, probability, bins=10) -> float`

Equal-width binning over `[0, 1]`, summing `bin weight * |observed - predicted|`.
The final bin is closed so that `p == 1.0` is counted.

### `calibration_curve_table(y_true, probability, bins=10) -> list[dict]`

One entry per non-empty bin with `bin`, `n`, `mean_predicted`, `observed_rate`.

### `binary_metrics(y_true, probability) -> dict`

Raises `ValueError` unless both classes are present. Returns `roc_auc`, `pr_auc`,
`brier_score`, `log_loss`, `ece_10`, `prevalence`, `calibration_intercept`,
`calibration_slope`, and `calibration_curve`.

The intercept and slope come from refitting a logistic regression of the outcome
on the score's logit. A slope near 1 and intercept near 0 mean the probabilities
are already on the right scale.

### `customer_bootstrap_interval(y_true, probability, *, metric="roc_auc", n_boot=1000, confidence=0.95, seed=42) -> dict`

Percentile interval that resamples customers, the unit of observation. Resamples
without both classes are skipped, and fewer than `max(30, n_boot // 4)` valid
resamples raises `ValueError`. `metric` accepts `roc_auc`, `pr_auc`, or
`brier_score`; anything else raises.

Returns `estimate`, `lower`, `upper`, `confidence`, `sampling_unit`, and
`valid_resamples`.

### `paired_customer_bootstrap(y_true, candidate, baseline, *, metric="roc_auc", n_boot=1000, confidence=0.95, seed=42) -> dict`

Same resampling, applied to both models on identical resamples so their errors
stay correlated. Raises `ValueError` on length mismatch. Returns `effect` (the
observed difference on full data), `lower`, `upper`, `confidence`,
`sampling_unit`, `valid_resamples`.

Unlike the single-model version, this one has no floor on valid resamples.

### `paired_mean_bootstrap(candidate, baseline, *, n_boot=1000, confidence=0.95, seed=42) -> dict`

Bootstraps the mean of per-customer differences, for metrics already computed per
customer such as the ranking scores. Raises `ValueError` on mismatched or empty
input. `sampling_unit` is `"eligible_customer"`.

---

## cip.artifacts

### `class ArtifactCompatibilityError(RuntimeError)`

Raised on a schema mismatch, a missing artifact, or a checksum mismatch.

### `write_json(path, payload) -> None`

Writes `indent=2, sort_keys=True, default=str` plus a trailing newline. Sorted
keys keep diffs between runs readable.

### `artifact_inventory(directory) -> dict[str, dict]`

Maps every file in the directory except `manifest.json` to `{"sha256", "bytes"}`.
Not recursive.

### `load_bundle(directory) -> dict`

The read path used by the dashboard. Raises `FileNotFoundError` when
`manifest.json` is missing, and `ArtifactCompatibilityError` when the manifest's
`artifact_schema_version` differs from the code's, when a listed artifact is
absent, or when any checksum does not match.

Returns six keys: `manifest`, `evaluation`, `customers`, `cohorts`, `segments`,
`recommendations`.

Checksums are verified for all 10 inventoried artifacts, but only 6 are loaded.
`segment_selection.parquet`, `recommendation_user_metrics.parquet`,
`cumulative_customer_revenue.parquet`, and both `.joblib` bundles are validated
and left on disk. Read them yourself with `pandas.read_parquet` or `joblib.load`.

---

## cip.provenance

`MANIFEST_SCHEMA_VERSION` and `ARTIFACT_SCHEMA_VERSION` are both `"1.0.0"`.

### `sha256_file(path) -> str`

Hex SHA-256, streamed in 1 MiB blocks.

### `code_version(project_root) -> str`

`git rev-parse HEAD`, with `+dirty` appended when `git status --porcelain` is
non-empty. Returns `"unavailable"` if git is missing or the command fails.

### `pseudonymise_customer_id(customer_id, salt="cip-portfolio-v1") -> str`

`f"cust_{sha256(f'{salt}:{customer_id}').hexdigest()[:12]}"`.

The salt is a constant in source. Anyone holding the source IDs and this
repository can recompute the mapping, so this is pseudonymisation, not
anonymisation.

### `build_manifest(*, config, transactions, cleaning_audit, project_root, input_path, artifacts) -> dict`

Assembles the manifest. `run_id` is the first 16 hex characters of
`sha256(json.dumps(config, sort_keys=True) + str(input_sha256))`. Field-by-field
documentation is in [reference-artifacts.md](reference-artifacts.md#manifestjson).

---

## cip.monitoring

### `population_stability_index(reference, current, bins=10) -> float`

PSI with quantile edges from the reference sample, outer edges widened to
infinity, and both distributions clipped at `1e-6` to keep the log finite. Raises
`ValueError` if either sample is empty after coercion. When the reference has
fewer than three distinct quantile edges, returns `0.0` if the means are close and
`inf` otherwise.

### `drift_report(reference, current, columns) -> dict`

Per column, `{"psi": float, "status": "review" | "within_tolerance"}` with the
threshold at `0.20`.

Computes the PSI twice per column, once for the value and once for the status.
Fine for a handful of features, wasteful over many.

```python
from cip.monitoring import drift_report

report = drift_report(baseline_df, current_df, ["recency_days", "frequency"])
# {'recency_days': {'psi': 0.109..., 'status': 'within_tolerance'}, ...}
```

See [How to monitor drift after deployment](howto-monitor-drift-after-deployment.md).

---

## Related

- [Reference: CLI and configuration](reference-cli.md)
- [Reference: artifacts](reference-artifacts.md)
- [Reference: SQL layer](reference-sql-layer.md)
- [Why evaluation is temporal](explanation-temporal-evaluation.md)
- [How uncertainty is estimated](explanation-uncertainty.md)
