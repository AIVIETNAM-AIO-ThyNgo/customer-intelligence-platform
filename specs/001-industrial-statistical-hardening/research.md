# Phase 0 Research and Decisions: Industrial and Statistical Hardening

**Branch**: `001-industrial-statistical-hardening` | **Date**: 2026-08-03 |
**Spec**: [spec.md](./spec.md) | **Plan**: [plan.md](./plan.md)

This document resolves the scientific and data-semantics decisions that the plan
requires before implementation. Each decision records the choice, its rationale,
the alternatives considered, and the implications for tasks, tests, and contracts.
Decisions locked in the spec's `## Clarifications` (Session 2026-08-03) are treated
as binding here and are not re-opened.

## Locked Clarifications (binding)

| ID | Decision | Source |
|---|---|---|
| C1 | Headline/business claims are computed on the **real UCI Online Retail II** dataset only; synthetic data is restricted to CI smoke tests and offline demos and may never back a headline claim. | Clarification Q1 → FR-006, SC-005/006 |
| C2 | Churn label = **no purchase within 90 days** after the feature cutoff (default `horizon_days = 90`; configurable). | Clarification Q2 → FR-007, SC-005 |
| C3 | Recommender evaluated by **leave-last-basket-out** temporal holdout; ranking metrics reported at **K = 10**. | Clarification Q3 → FR-014/016, SC-006 |
| C4 | Churn threshold minimises a **margin-based expected net cost** (per-customer offer cost vs expected retained gross margin); the effective ratio is derived, not asserted; flags are a prioritisation heuristic, not an optimal policy. | Clarification Q4 → FR-012 |
| C5 | Segment display labels are permitted only at **mean ARI ≥ 0.75** across ≥ 100 resamples and multiple seeds; otherwise neutral IDs + explicit instability statement. | Clarification Q5 → FR-021, SC-008 |

## R1: Online Retail II source, structure, licence, and checksum

- **Decision**: The real source is the officially distributed UCI **Online Retail II**
  workbook (dataset 502), an `.xlsx` file with two sheets, `Year 2009-2010` and
  `Year 2010-2011`. Columns: `Invoice, StockCode, Description, Quantity, InvoiceDate,
  Price, Customer ID, Country`, mapped onto the canonical schema by
  `src/cip/data/loader.py::_RAW_RENAME`. Both sheets are concatenated. The file is
  identified by SHA-256 recorded in the run manifest (`input_sha256`); a
  documented, checksum-verified CSV conversion is an accepted alternative but the
  `.xlsx` is authoritative.
- **Rationale**: The README previously instructed users to download a CSV that UCI
  no longer distributes; ingestion must match the real artefact (a ~43.5 MB `.xlsx`).
  Recording the checksum satisfies Principle IV (provenance) and FR-003/FR-004.
- **Alternatives considered**: (a) Kaggle mirror CSVs — rejected: unstable identity,
  licence ambiguity. (b) Single-sheet ingestion — rejected: silently drops the
  2009–2010 cohort and biases retention/tenure.
- **Implications**: T008 documents sheets/headers/licence/citation; T026 implements
  explicit `.xlsx` + documented-CSV ingestion; contract `data-source.schema.json`
  enumerates the two source types and required file identity fields.
- **Attribution**: Chen, D. (2019). Online Retail II. UCI Machine Learning
  Repository. https://doi.org/10.24432/C5CG6D — CC BY 4.0.

## R2: Returns, cancellations, and net-revenue treatment

- **Decision**: Cancellation invoices (`Invoice` beginning with `C`) and negative
  `Quantity` lines are **retained** as net-negative transactions, not discarded.
  Derived columns: `gross_revenue = quantity * price` (positive economic activity),
  `net_revenue = quantity * price` including sign, and `is_return` (bool). Rows
  excluded (and counted in the cleaning audit) are limited to: missing `customer_id`,
  invalid/unparseable dates, non-positive `price`, zero `quantity`, and exact
  duplicates. Analytics use `net_revenue` for monetary/LTV-style aggregates and
  document the choice; a gross-only sensitivity view is available.
- **Rationale**: The prior loader dropped all non-positive quantities/prices,
  inflating revenue, frequency, and retention (audit P0 on data-layer). Constitution
  §Data requires explicit return/cancellation policy with audit counts (FR-005).
- **Alternatives considered**: (a) Net returns against the original line — rejected
  for v1: requires reliable return-to-invoice linkage the dataset does not provide.
  (b) Drop returns — rejected: biases every monetary metric upward.
- **Implications**: T022/T027 tests + implementation; `CleaningAudit` fields
  (`return_rows`, `cancellation_rows`, …) surface in the manifest (R8, contracts).

## R3: Churn estimand, snapshots, temporal roles, and censoring

- **Decision**: Estimand = *risk that a customer makes no purchase in the 90 days
  after an as-of snapshot date* (C2). Construct multiple rolling as-of snapshots
  spaced `snapshot_spacing_days = 120` apart (spacing ≥ horizon, enforced by
  `RunConfig.validate`). Features are computed strictly before each cutoff; the
  label window is `[cutoff, cutoff + 90d)`. Temporal roles: **earlier** snapshots =
  train; a **later** snapshot = calibration + threshold selection (validation); the
  **latest complete** snapshot = final test, untouched until choices are locked.
- **Rationale**: Directly repairs the resubstitution-bias P0 (in-sample threshold)
  and satisfies Principle II and FR-007/008/011.
- **Alternatives considered**: (a) Single random `train_test_split` — rejected:
  ignores time. (b) Random K-fold on one snapshot — rejected: leaks and understates
  uncertainty (see R5).
- **Edge handling**: a snapshot with one class, too few positives, or incomplete
  label follow-up is skipped with a recorded reason (FR-029; T035 tests).

## R4: Calibration and decision-policy estimand

- **Decision**: Probabilities are calibrated with **Platt scaling fitted on
  validation predictions only** and reported with Brier score, log loss, and a
  calibration curve/summary (FR-010). The decision policy minimises a **margin-based
  expected net cost** (C4): for a contacted customer, expected cost combines the
  per-customer `offer_cost` against `expected_retained_gross_margin` weighted by
  predicted churn risk; the threshold is chosen on validation only and evaluated
  once on the locked test set. Output is labelled a **prioritisation heuristic**;
  every churn artefact carries the non-causal warning (propensity ≠ uplift, FR-013).
- **Rationale**: A high AUC does not imply trustworthy probabilities; the arbitrary
  5:1 FP/FN ratio was flagged (audit). Margin-derivation removes the asserted ratio.
- **Alternatives considered**: (a) Isotonic calibration — viable but needs more
  validation data than the snapshot provides; Platt preferred for stability.
  (b) Fixed 5:1 ratio + sensitivity — retained only as a sensitivity comparator.
- **Open parameter — `NEEDS CLARIFICATION` (planning-level, non-blocking)**:
  concrete default values for `offer_cost` and `expected_retained_gross_margin`
  (currency and magnitude) to seed the margin model. Until set, the policy reports a
  cost **curve** across a documented margin range rather than a single default flag
  list. Code currently ships a simple `heuristic_cost = fp·cost_fp + fn·cost_fn`
  (see Gap G5) and must be migrated to the margin model in T046.

## R5: Churn baselines and the uncertainty sampling unit

- **Decision**: Compare the candidate against three references: **no-skill /
  prevalence**, **recency-only** (a monotone rule on days-since-last-purchase), and
  a documented **business-rule** baseline. Uncertainty is estimated by **bootstrap
  over customers** on the paired final-test predictions (one record per customer per
  snapshot), never over the five CV fold scores.
- **Rationale**: Repairs two P0s — the naïve paired t-test on correlated folds and
  the fold-level bootstrap CI (Bengio & Grandvalet). The customer is the intended
  population unit (Principle II; FR-009/010; SC-007).
- **Alternatives considered**: (a) `ttest_rel` on 5 folds — rejected. (b) Time-block
  bootstrap — kept as the fallback when multiple records per customer are evaluated.
- **Implications**: `src/cip/evaluation/bootstrap.py` (`customer_bootstrap_interval`,
  `paired_customer_bootstrap`); the fold-level `stats.py` path is removed from the
  churn gate (T047).

## R6: Recommendation split, eligibility, baselines, metrics, cold-start

- **Decision**: **Leave-last-basket-out** (C3): each eligible customer's final
  invoice is the held-out target; training uses only prior interactions. **Eligible
  user** = a customer with ≥ 2 invoices (so a held-out basket and a training history
  both exist). Compare the item-KNN candidate against **random**, **popularity**,
  and **simple co-occurrence** baselines on the *identical* eligible-user set.
  Report **Recall@10, NDCG@10, MAP@10**, catalogue coverage, mean recommended
  popularity (popularity bias), latency, paired per-user effect sizes with
  customer-level intervals. Cold-start / history-free customers receive a documented
  **popularity fallback**. Scoring uses `1 − distance` only for cosine; other
  metrics require an explicitly defined, tested transformation (FR-017).
- **Rationale**: "Returns unowned stock codes" proved execution, not usefulness
  (audit P0). Shared eligible users and a popularity baseline make "useful" testable
  (SC-006).
- **Alternatives considered**: leave-last-item (rejected: less realistic for basket
  retail); global date split (rejected: excludes customers with no post-T activity).
- **Gaps to close in implementation**: current `evaluate_recommender` compares only
  to a popularity baseline and defaults `k = 5`; T052/T057/T059 add random +
  co-occurrence baselines and set the reporting cutoff to K = 10 (Gaps G3, G4).

## R7: Cohort retention definition and mature-cohort comparison

- **Decision**: Metric = **period retention** (a cohort is "retained" in cohort-age
  month *m* if it has any purchase activity that month). Build a **complete
  cohort-age grid**: every (cohort_month, months_since) cell up to each cohort's
  observable maximum age exists, distinguishing *observed-zero*, *censored*
  (cohort not yet that old), and *unavailable*. Cross-cohort averages are restricted
  to a common mature age window; newer cohorts are excluded from the average beyond
  their observable horizon.
- **Rationale**: The prior SQL produced a sparse grid, letting missing months read
  as zero and averaging across right-censored cohorts (audit). FR-018/019.
- **Alternatives considered**: rolling and return retention — documented as
  alternatives; period retention chosen for interpretability and dashboard clarity.

## R8: Correct gap-statistic selection and cluster stability

- **Decision**: Select *k* by combining (a) silhouette, (b) a **correctly
  implemented gap statistic with simulation standard error and the Tibshirani
  "smallest k such that Gap(k) ≥ Gap(k+1) − s_{k+1}" one-SE rule**, (c) **bootstrap
  stability** measured by mean **Adjusted Rand Index** across ≥ 100 resamples and
  multiple seeds, (d) minimum cluster size, and (e) business interpretability.
  Neutral cluster IDs are always retained; rule-based display labels appear only
  when mean ARI ≥ 0.75 (C5), else the report ships neutral IDs + an instability
  statement.
- **Rationale**: The prior gap used only mean reference log-inertia (no SE, no
  selection rule) and disagreed with silhouette without investigation; segment names
  were assigned by monetary rank alone (audit P0). FR-020/021; SC-008.
- **Alternatives considered**: silhouette-only (rejected — the original defect);
  gap-only (rejected — ignores stability/interpretability).

## R9: Reference machine and performance-measurement protocol

- **Decision** (resolves the SC-011 deferral): the documented reference machine is
  an **Apple Silicon (arm64) laptop, 16 GB RAM, Python 3.11, no GPU, warm OS page
  cache**. Performance is measured as the median of 3 runs after one warm-up, on the
  full real dataset (~1.07 M lines). Targets: pipeline ≤ 10 min; cached dashboard
  page < 3 s; single recommendation < 1 s. Results recorded in
  `release-evidence.md` (T091).
- **Rationale**: SC-011 was unmeasurable without a named machine; this pins it
  without adding cloud/hardware scope.
- **Alternatives considered**: a CI runner as reference — rejected: variable and
  not representative of the reviewer's workstation.

## Cross-Artifact Gap-Check (analyze) Findings

Recorded during this Phase 0 pass so implementation tasks can close them.

| ID | Severity | Finding | Owning task(s) |
|---|---|---|---|
| G1 | High | Constitution was not installed at `.specify/memory/constitution.md` (only the unfilled template); breaks agents that load it and violates CHK001. **Fixed in this pass** by copying the ratified root `constitution.md` into place. | T002 (now satisfied) |
| G2 | High | `data/processed/` holds stale **old-pipeline** artifacts (`evaluation.json` = {chosen_k, threshold, model_comparison, auc_ci}; no `recommendations.parquet`/`segment_model.joblib`), incompatible with the new `pipeline.py` and `artifacts.load_bundle`; the dashboard would fail its compatibility check. Re-run the pipeline before release. | T031, T060, T090 |
| G3 | Medium | `RunConfig.recommendation_k = 5` and `evaluate_recommender` report at k = 5, but clarified FR-016/SC-006 require **K = 10**. | T059 (and config default) |
| G4 | Medium | `evaluate_recommender` compares only to a **popularity** baseline; FR-015 also requires **random** and **co-occurrence** baselines on identical eligible users. | T052, T057 |
| G5 | Medium | Decision cost is still `fp·cost_fp + fn·cost_fn` with the old 5:1 ratio (`offer_cost=1.0`, `missed_opportunity_cost=5.0`); clarified FR-012 requires a **margin-based** expected-net-cost default. `RunConfig` lacks a gross-margin/retention-response parameter. | T046 (+ R4 open parameter) |
| G6 | Low | `plan.md` / `tasks.md` task text predates the five locked clarifications; the specifics now live in the spec's `## Clarifications` and this `research.md`. Tasks should cite the locked values (90d, K=10, margin cost, ARI ≥ 0.75, real-data headline) when implemented — no contradiction, only under-specification. | T010, T011, T046, T059, T065 |

**FR coverage**: all 30 functional requirements map to at least one task in
`tasks.md`; no uncovered requirement or orphan task was found. No **critical**
cross-artifact contradiction remains open after G1 was fixed; G2–G5 are
implementation deltas to be closed by their owning tasks, not spec conflicts.
