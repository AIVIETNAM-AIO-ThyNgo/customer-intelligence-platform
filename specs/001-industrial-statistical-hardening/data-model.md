# Data Model: Industrial and Statistical Hardening

**Branch**: `001-industrial-statistical-hardening` | **Date**: 2026-08-03 |
**Spec**: [spec.md](./spec.md) | **Research**: [research.md](./research.md)

Entities are derived from the spec's Key Entities and reconciled with the
implemented package (`src/cip/data/contracts.py`, `src/cip/config.py`,
`src/cip/provenance.py`, `src/cip/artifacts.py`). Types are logical; storage is
Parquet (tabular), JSON (manifests/evaluation), or joblib (fitted models).
Temporal invariants are non-negotiable per constitution Principle II.

## Entity: Data Source

Explicit real or synthetic input; the pipeline never guesses.

| Field | Type | Notes / Invariant |
|---|---|---|
| `data_source` | enum(`synthetic`,`uci`) | Required; no default resolution. |
| `input_path` | path \| null | Required iff `data_source = uci`. |
| `input_sha256` | string(64) \| null | Recorded for real sources. |
| `licence` | string | CC BY 4.0 for UCI 502. |
| `sheets` | string[] | `["Year 2009-2010","Year 2010-2011"]` for UCI. |
| `is_simulation` | bool | Derived: `data_source == "synthetic"`. |

**Rules**: FR-001, FR-003. A `uci` source without `input_path` is a hard error
(`RunConfig.validate`).

## Entity: Transaction (canonical cleaned line)

One customer–product event after cleaning. Column order is fixed
(`contracts.TRANSACTION_COLUMNS`).

| Field | Type | Notes / Invariant |
|---|---|---|
| `invoice` | string | Cancellation invoices begin with `C`. |
| `stock_code` | string | Catalogue identifier. |
| `description` | string | Product description (dashboard display). |
| `quantity` | int | May be negative (returns/cancellations). |
| `invoice_date` | datetime | Parseable; invalid dates excluded + counted. |
| `price` | float | > 0 after cleaning. |
| `customer_id` | int | Non-null after cleaning; pseudonymised in published output. |
| `country` | string | Free-text country. |
| `is_return` | bool | True for negative-quantity / cancellation lines. |
| `gross_revenue` | float | `abs(quantity) * price` — economic activity. |
| `net_revenue` | float | `quantity * price` including sign. |
| `line_revenue` | float | Retained for backward compatibility (= `net_revenue`). |

**Rules**: FR-005 (returns retained, not dropped); excluded rows are limited to
missing ID, invalid date, non-positive price, zero quantity, exact duplicate.

## Entity: Cleaning Audit

Per-run count of every cleaning decision (`contracts.CleaningAudit`).

| Field | Type |
|---|---|
| `input_rows`, `output_rows` | int |
| `missing_customer_rows`, `invalid_date_rows`, `invalid_price_rows` | int |
| `zero_quantity_rows`, `duplicate_rows` | int |
| `return_rows`, `cancellation_rows` | int |

**Invariant**: `output_rows = input_rows − (excluded rows)`; returns/cancellations
are counted but **not** subtracted from `output_rows`. **Rules**: FR-005, embedded
in the Run Manifest.

## Entity: Run Config (reproducibility inputs)

Every value that can change a run's output (`config.RunConfig`). Serialised
verbatim into the manifest.

| Field | Type | Default | Notes |
|---|---|---|---|
| `data_source` | enum | `synthetic` | See Data Source. |
| `input_path` | path\|null | null | Required for `uci`. |
| `output_dir` | path | `data/processed` | |
| `seed` | int | 42 | `RANDOM_SEED`. |
| `synthetic_customers` | int | 2000 | ≥ 50. |
| `horizon_days` | int | 90 | Churn label window (C2). |
| `snapshot_spacing_days` | int | 120 | Must be ≥ `horizon_days`. |
| `recommendation_k` | int | 5 → **10** | Reporting cutoff must be 10 (C3, Gap G3). |
| `recommendation_mode` | enum | `replenishment` | or `discovery`. |
| `offer_cost` | float | 1.0 | Migrating to margin model (C4, Gap G5). |
| `missed_opportunity_cost` | float | 5.0 | Sensitivity comparator only after C4. |
| `contact_capacity_fraction` | float | 0.20 | In (0, 1]. |
| `pseudonymise_ids` | bool | true | Published IDs pseudonymised. |
| `bootstrap_samples` | int | 500 | Customer-level bootstrap draws. |

## Entity: Run Manifest

Immutable provenance record written per run (`provenance.build_manifest`).

| Field | Type | Notes |
|---|---|---|
| `manifest_schema_version` | semver | `1.0.0`. |
| `artifact_schema_version` | semver | `1.0.0`; dashboard compatibility key. |
| `run_id` | string(16) | Hash of stable config + source hash. |
| `run_timestamp_utc` | ISO-8601 | |
| `data_source`, `is_simulation` | enum, bool | |
| `input_path`, `input_sha256` | string\|null | |
| `row_count`, `customer_count` | int | |
| `date_min`, `date_max` | ISO-8601 | Cleaned range. |
| `cleaning_audit` | Cleaning Audit | Embedded. |
| `configuration` | Run Config | Embedded verbatim. |
| `code_version` | string | Git commit `+dirty` marker. |
| `python_hash_seed` | string | `PYTHONHASHSEED` or `not-set`. |
| `artifacts` | map<name,{sha256,bytes}> | Inventory for compatibility checks. |

**Rules**: FR-004, SC-002 (100% of runs carry every field), Principle IV.

## Entity: Observation Snapshot

A dated evaluation frame with an assigned temporal role.

| Field | Type | Invariant |
|---|---|---|
| `cutoff` | date | Feature/label boundary. |
| `label_window` | [cutoff, cutoff + `horizon_days`) | 90-day default. |
| `role` | enum(`train`,`validation`,`test`) | Roles temporally ordered; `test` latest. |
| `eligible_population` | int | Customers active before `cutoff`. |
| `skipped_reason` | string\|null | One-class / too-few-positives / incomplete follow-up. |

**Invariant (NON-NEGOTIABLE)**: every feature timestamp `< cutoff`; final-`test`
labels never influence features, model, calibration, or threshold. **Rules**:
FR-007/008/011, SC-004.

## Entity: Customer Feature Record

Per-customer features as of a snapshot (RFM + tenure).

| Field | Type |
|---|---|
| `customer_id` | int (pseudonymised on publish) |
| `recency_days`, `frequency`, `tenure_days` | int |
| `monetary`, `avg_order_value` | float |
| `snapshot_cutoff` | date |

**Invariant**: no field uses information dated ≥ `snapshot_cutoff`. Dashboard
`customer_features.parquet` additionally carries `segment`, `churn_proba`,
`decision`, `recommendation` display fields sourced from locked artifacts.

## Entity: Model Evaluation (churn)

Predictions and metrics on the locked test set (`pipeline.py` churn report).

| Field | Type | Notes |
|---|---|---|
| `estimand` | string | "risk of no purchase in the 90 days after an as-of snapshot". |
| `snapshots`, `populations` | object | Snapshot boundaries + per-role sizes. |
| `candidate` | metrics | ROC-AUC, PR-AUC, Brier, log-loss, calibration. |
| `baselines.prevalence`, `baselines.recency_only` | metrics | + business-rule baseline (Gap-closing). |
| `roc_auc_interval` | [lo, hi] | **Customer** bootstrap. |
| `recency_only_auc_effect` | paired interval | Effect size vs recency baseline. |
| `locked_policy` | Decision Policy | See below. |
| `threshold_selected_on` | const `validation` | |
| `final_test_used_for_selection` | const `false` | SC-004 guard. |
| `calibration_method` | string | "Platt scaling fitted on validation predictions only". |

**Rules**: FR-009/010, SC-005, SC-007.

## Entity: Decision Policy (locked)

| Field | Type | Notes |
|---|---|---|
| `threshold` | float in (0,1) | Selected on validation only. |
| `true_positive`/`false_positive`/`true_negative`/`false_negative` | int | On locked test. |
| `contacted`, `contact_fraction` | int, float | |
| `expected_net_cost` | float | Margin-based (C4); replaces `heuristic_cost` (Gap G5). |
| `warning` | string | Non-causal prioritisation notice (FR-013). |

## Entity: Recommendation Result

Ranked next-basket suggestion (`recommender.Recommendation` + report).

| Field | Type | Notes |
|---|---|---|
| `customer_id` | int | Pseudonymised on publish. |
| `stock_code`, `description` | string | Product identity + display name. |
| `score` | float | Valid transform of distance (cosine: `1 − d`). |
| `is_popularity_fallback` | bool | Cold-start policy flag. |
| `run_id` | string | Provenance link. |

Report-level: `candidate`/`popularity_baseline`/`random_baseline`/`cooccurrence_baseline`
each `{recall, ndcg, map}` @K=10; `effects` (paired per-user intervals);
`catalogue_coverage`; `mean_recommended_popularity`; `beats_popularity_on_ndcg`;
`cold_start_policy`; `k = 10`. **Rules**: FR-014/015/016/017, SC-006.

## Entity: Cohort Cell

One (cohort, age) cell in the complete grid.

| Field | Type | Invariant |
|---|---|---|
| `cohort_month` | date | Acquisition month. |
| `months_since` | int ≥ 0 | Cohort age. |
| `active_customers`, `cohort_size` | int | |
| `retention_rate` | float in [0,1] | Period retention (R7). |
| `observability` | enum(`observed`,`observed_zero`,`censored`,`unavailable`) | Distinguishes 0 from missing. |

**Invariant**: month-0 retention = 1.0; a cell is `censored` when the cohort has
not reached that age. **Rules**: FR-018/019, SC (retention honesty).

## Entity: Segment Assignment

| Field | Type | Notes |
|---|---|---|
| `customer_id` | int | |
| `cluster_id` | int | **Neutral** identifier, always present. |
| `display_label` | string\|null | Non-null only if mean ARI ≥ 0.75 and rule matches (C5). |
| `method_version`, `seed` | string, int | |
| `stability_ari` | float | Mean ARI over ≥ 100 resamples. |

**Rules**: FR-020/021, SC-008. Business actions must not be inferred from labels
alone (Principle V).

## Entity: Evidence Claim

Machine-readable link from a human statement to reproducible evidence
(`docs/claims.json`).

| Field | Type | Notes |
|---|---|---|
| `claim_id` | string | |
| `statement` | string | As shown to a reviewer. |
| `run_id` | string | Manifest link. |
| `metric`, `population`, `time_window` | string | Definitions. |
| `baseline`, `uncertainty` | string | Comparator + interval. |
| `assumptions`, `limitations` | string[] | |
| `data_source`, `is_simulation` | enum, bool | Real vs simulated (C1). |

**Rules**: FR-006/030, SC-003/009. A claim backed by `is_simulation = true` may
not be a headline/business claim.

## Relationship Summary

- A **Run Manifest** references exactly one **Data Source** and lists all
  **artifacts** (Model Evaluation, Cohort Cells, Segment Assignments,
  Recommendation Results) produced under one **Run Config**.
- **Observation Snapshots** partition **Transactions** in time and yield
  **Customer Feature Records** → **Model Evaluation** → **Decision Policy**.
- **Evidence Claims** point back to a `run_id` and a specific metric/population,
  making every headline traceable (the release gate, SC-009).
