# Implementation Plan: Industrial and Statistical Hardening

**Branch**: `001-industrial-statistical-hardening` | **Date**: 2026-08-02 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/001-industrial-statistical-hardening/spec.md`

**Note**: Brownfield modernization of the existing Customer Intelligence Platform.

## Summary

Harden the existing offline customer analytics prototype so a clean run is
traceable, real and synthetic data cannot be confused, churn and recommendation
experiments use temporal holdouts, uncertainty is estimated at defensible sampling
units, cohort/segment outputs are honestly interpreted, and the dashboard consumes
versioned artifacts. Preserve reusable Python modules while replacing the duplicate
offline verifier with explanatory, executable notebooks.

## Technical Context

**Language/Version**: Python 3.11

**Primary Dependencies**: pandas, NumPy, DuckDB, PyArrow, scikit-learn, SciPy,
Streamlit, Jupyter/nbclient; Pandera for dataframe contracts; joblib for local model
artifacts; Ruff and mypy for static quality checks

**Storage**: Local source files (`.xlsx` or declared CSV conversion), Parquet
analytical artifacts, JSON run manifests/evaluation summaries, joblib model bundles

**Testing**: pytest unit/contract/integration tests, notebook execution via nbclient,
Streamlit smoke tests, Ruff, mypy

**Target Platform**: macOS/Linux developer workstation; offline-capable

**Project Type**: Python analytical package + batch CLI + Streamlit dashboard +
research notebooks

**Performance Goals**: Process approximately 1.1 million transaction lines in no
more than 10 minutes on the documented reference workstation; cached dashboard
pages under 3 seconds; individual recommendation under 1 second

**Constraints**: Five-person team, approximately three weeks; no cloud service,
authentication, streaming system, or causal uplift claim; final temporal test data
must remain locked; synthetic results must remain visibly simulated

**Scale/Scope**: One primary retail dataset, up to approximately 25,000 customers
and 10,000 products, seven notebooks, one dashboard, one local artifact registry

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Gate | Pre-design status | Required evidence |
|---|---|---|
| Evidence before claims | PASS WITH WORK | Claim registry and rewritten business document planned |
| Temporal/statistical integrity | PASS WITH WORK | Rolling snapshots, locked test, customer/block bootstrap planned |
| Library/notebook separation | PASS | `src/cip` remains authoritative; notebooks import package |
| Reproducibility/provenance | PASS WITH WORK | Lockfile, import-origin test, explicit source and manifest planned |
| Decision-centred UX | PASS WITH WORK | Dashboard evidence/limitations and neutral labels planned |
| Data/safety constraints | PASS WITH WORK | Workbook ingestion, return policy, pseudonymised output planned |
| Complexity constraint | PASS | Single package, local artifacts, notebooks and one dashboard retained |

Implementation MUST stop if Phase 0 cannot identify defensible temporal windows,
an eligible recommendation test population, or an observational unit for each
interval. In that event, the corresponding output must be downgraded to descriptive
or simulation-only rather than forcing a statistical claim.

### Post-Design Constitution Re-Check (2026-08-03)

Re-run after Phase 0/1 artifacts (`research.md`, `data-model.md`, `contracts/`,
`quickstart.md`) and the Session 2026-08-03 clarifications were produced.

| Gate | Post-design status | Evidence |
|---|---|---|
| Evidence before claims | PASS | Headline claims bound to the real UCI run only (FR-006); `docs/claims.json` gates on `is_simulation=false` (T076/T084); evaluation contract carries `is_simulation`. |
| Temporal/statistical integrity | PASS | 90-day label + rolling snapshots (research R3); customer-level bootstrap (R5); `final_test_used_for_selection=false` in the evaluation contract. |
| Library/notebook separation | PASS | `src/cip` authoritative; notebooks import the package (FR-025/026). |
| Reproducibility/provenance | PASS | Run-manifest contract + explicit `--data-source` + import-origin test; constitution installed at `.specify/memory/constitution.md`. |
| Decision-centred UX | PASS | Dashboard-artifacts contract lists evidence/limitation display requirements; margin cost described as a heuristic (FR-012). |
| Data/safety constraints | PASS | Returns/cancellations retained + audited (research R2); pseudonymised IDs. |
| Complexity constraint | PASS | Single package + local artifacts + notebooks + one dashboard; no new components. |

Confirmed: final-test artifacts are not readable by model/threshold selection stages
(temporal role guard) and notebooks contain no duplicated production algorithms. No
unresolved non-negotiable gate remains; `/speckit.implement` is unblocked once the
stale `data/processed/` bundle is regenerated (research Gap G2).

## Phase 0: Research and Decisions

Create `research.md` documenting:

1. The official Online Retail II workbook structure, licence, header/sheet mapping,
   cancellation conventions, and checksum strategy.
2. Net-revenue treatment for returns/cancellations and sensitivity alternatives.
3. Churn estimand, eligibility, snapshot cadence, horizon, temporal train/
   validation/test boundaries, and censoring policy.
4. Calibration method and decision-policy estimand, including why propensity is
   not uplift.
5. Meaningful churn baselines and the resampling unit for performance uncertainty.
6. Temporal recommendation split, eligible-user definition, baselines, metrics,
   cold-start policy, and paired uncertainty method.
7. Cohort retention definition and mature-cohort comparison policy.
8. Correct gap-statistic selection rule and cluster-stability design.
9. Reference-machine definition and performance measurement protocol.

Any unresolved material decision MUST be marked `NEEDS CLARIFICATION` and resolved
with `/speckit.clarify` before Phase 1.

## Phase 1: Design and Contracts

Create:

- `data-model.md`: entities from the specification with fields, invariants,
  temporal relationships, and lifecycle.
- `contracts/data-source.schema.json`: supported source types, file identity and
  ingestion configuration.
- `contracts/run-manifest.schema.json`: required provenance fields and artifact list.
- `contracts/evaluation.schema.json`: prediction population, metrics, uncertainty,
  baselines, threshold policy and limitations.
- `contracts/dashboard-artifacts.schema.json`: artifact versions and compatibility.
- `quickstart.md`: clean environment, explicit synthetic smoke run, optional real
  data preparation, full validation, notebook execution and dashboard launch.

Post-design Constitution Check MUST confirm that final-test artifacts cannot be
read by model/threshold selection stages and that notebooks contain no duplicated
production algorithms.

## Statistical Design

### Churn

- Construct multiple as-of-date snapshots with features strictly before cutoff and
  labels in the subsequent fixed horizon (default 90 days; snapshot spacing ≥ horizon).
- Use earlier snapshots for training, a later snapshot for calibration and threshold
  selection, and the latest complete snapshot as final test.
- Prevent the same customer's temporally related records from creating an
  unjustified independence assumption; use customer-aware or time-block methods.
- Compare the candidate against no-skill, recency-only, and documented business-rule
  baselines.
- Report ROC-AUC, PR-AUC, Brier score, log loss, calibration curve/summary, confusion
  quantities at the locked threshold, and a margin-based expected net cost (derived from
  per-customer offer cost vs expected retained gross margin) with ratio and capacity
  sensitivity; describe flags as a prioritisation heuristic, not an optimal policy.
- Bootstrap paired final-test predictions at the customer level when one record per
  customer is evaluated; otherwise use the dependence-aware unit selected in research.

### Recommendation

- Use a leave-last-basket-out holdout: hold out each eligible customer's final invoice
  (eligible = ≥2 invoices) and train only on prior interactions.
- Compare item-neighbour candidate, random, popularity, and simple co-occurrence
  methods on the same eligible users.
- Report Recall@10, NDCG@10, MAP@10 (default cutoff K=10), catalogue coverage,
  popularity concentration, cold-start coverage, latency, paired effect sizes and
  customer-level intervals.
- Support only metrics whose distance-to-score transformation is defined and tested.

### Segmentation and Retention

- Generate a complete cohort-age grid with explicit observable/censored status.
- Rename current `ltv` output to cumulative historical revenue unless Phase 0
  defines and justifies a future-value estimand.
- Select cluster count using silhouette, correctly implemented gap evidence,
  bootstrap stability, minimum sizes and interpretability.
- Preserve neutral cluster IDs; human-readable labels are a separate rule-governed
  presentation layer, permitted only when mean ARI ≥ 0.75 across ≥100 resamples and
  multiple seeds (else ship neutral IDs plus an explicit instability statement).

## Project Structure

### Documentation (this feature)

```text
specs/001-industrial-statistical-hardening/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── data-source.schema.json
│   ├── run-manifest.schema.json
│   ├── evaluation.schema.json
│   └── dashboard-artifacts.schema.json
├── checklists/
│   └── quality.md
└── tasks.md
```

### Source Code (repository root)

```text
.specify/
└── memory/
    └── constitution.md

src/cip/
├── action/
│   ├── recommender.py
│   └── evaluation.py
├── data/
│   ├── contracts.py
│   ├── generate.py
│   ├── loader.py
│   └── provenance.py
├── evaluation/
│   ├── bootstrap.py
│   ├── calibration.py
│   ├── metrics.py
│   ├── stats.py          # legacy fold-level t-test/bootstrap; usage removed in T047
│   └── temporal.py
├── scoring/
│   ├── churn_dataset.py
│   ├── churn_model.py
│   └── decision_policy.py
├── segmentation/
│   ├── kmeans_segments.py
│   └── stability.py
├── sql_layer/
│   └── analytics.py
├── artifacts.py
├── cli.py
├── config.py
└── pipeline.py

notebooks/
├── 00_data_audit_and_problem_definition.ipynb
├── 01_cohort_retention_and_censoring.ipynb
├── 02_segmentation_selection_and_stability.ipynb
├── 03_churn_temporal_evaluation.ipynb
├── 04_recommender_temporal_evaluation.ipynb
├── 05_statistical_comparison_and_decision_policy.ipynb
└── 06_executive_case_study.ipynb

sql/
├── cohort_retention.sql
├── cumulative_customer_revenue.sql
└── customer_features.sql

app/
└── dashboard.py

tests/
├── contract/
├── integration/
├── unit/
└── conftest.py

scripts/
└── run_pipeline.py
```

**Structure Decision**: Retain a single installable Python package and a separate
Streamlit entry point. Add notebooks only as research/presentation consumers of the
package. Replace `scripts/verify_core.py` with notebook and automated-test coverage;
retain `scripts/run_pipeline.py` as the batch automation entry point.

## Delivery Sequence

1. Foundation: environment, contracts, explicit sources, provenance and raw-data audit.
2. MVP: trustworthy retention/cohort outputs and a manifest-backed dashboard shell.
3. Churn: temporal snapshots, calibration, locked policy and final-test evidence.
4. Recommendation: temporal evaluation, baselines, cold-start and evidence artifacts.
5. Segmentation: correct selection, stability and honest labels.
6. Communication: notebooks, claim registry, business document and full dashboard.
7. Release: clean-room quickstart, performance checks, Spec Kit analysis and checklist.

## Complexity Tracking

No constitution violations are planned. Seven notebooks are justified because each
represents a distinct research question and independently reviewable evidence chain;
they reuse one production package rather than adding separate implementations.
