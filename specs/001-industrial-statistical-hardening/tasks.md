---

description: "Tasks to harden the Customer Intelligence Platform for industrial and statistical credibility"

---

# Tasks: Industrial and Statistical Hardening

**Input**: Design documents from `/specs/001-industrial-statistical-hardening/`

**Prerequisites**: `plan.md`, `spec.md`; Phase 0 tasks create `research.md`,
`data-model.md`, `quickstart.md`, and `contracts/`

**Tests**: Tests are mandatory under the project constitution. For behavioural
tasks, write the listed tests first and confirm that they fail for the intended
reason before implementation.

**Organization**: Tasks are grouped by independently testable user stories.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel because it targets different files and has no unmet dependency.
- **[Story]**: Maps the task to a specification user story.
- Every task names the intended repository-relative file.

## Phase 1: Spec Kit and Project Setup

**Purpose**: Correct the brownfield Spec Kit layout and establish enforceable quality tooling.

- [ ] T001 Move the nested Spec Kit scaffold so `.specify/` is at the repository root and preserve local customisations in `.specify/`
- [ ] T002 Install the approved constitution at `.specify/memory/constitution.md`
- [ ] T003 Create feature directory `specs/001-industrial-statistical-hardening/` and install `spec.md`, `plan.md`, `tasks.md`, and `checklists/quality.md`
- [ ] T004 [P] Pin Python 3.11 and add locked dependency management in `pyproject.toml` and `uv.lock`
- [ ] T005 [P] Configure Ruff and mypy in `pyproject.toml`
- [ ] T006 [P] Add CI checks for pytest, Ruff, mypy, notebook execution, and artifact contracts in `.github/workflows/ci.yml`, pinning Python 3.11 (`.python-version`) and installing from `uv.lock` via `uv sync --locked`
- [ ] T007 Add an import-origin assertion and isolated test command to `tests/test_environment.py` and `Makefile`

---

## Phase 2: Research and Design Gates

**Purpose**: Resolve scientific and data semantics before implementation.

- [ ] T008 Research official Online Retail II workbook, sheets, headers, licence, cancellations, and checksums in `specs/001-industrial-statistical-hardening/research.md`
- [ ] T009 Define return/net-revenue alternatives and sensitivity policy in `specs/001-industrial-statistical-hardening/research.md`
- [ ] T010 Define churn estimand, eligibility, horizons, snapshots, final-test lock, calibration and uncertainty unit in `specs/001-industrial-statistical-hardening/research.md`
- [ ] T011 Define recommendation temporal split, eligible users, baselines, metrics, cold-start policy and uncertainty unit in `specs/001-industrial-statistical-hardening/research.md`
- [ ] T012 Define cohort retention, censoring, cluster stability and correct gap selection in `specs/001-industrial-statistical-hardening/research.md`
- [ ] T013 Create entity definitions and temporal invariants in `specs/001-industrial-statistical-hardening/data-model.md`
- [ ] T014 [P] Define source contract in `specs/001-industrial-statistical-hardening/contracts/data-source.schema.json`
- [ ] T015 [P] Define provenance contract in `specs/001-industrial-statistical-hardening/contracts/run-manifest.schema.json`
- [ ] T016 [P] Define evaluation contract in `specs/001-industrial-statistical-hardening/contracts/evaluation.schema.json`
- [ ] T017 [P] Define dashboard artifact compatibility contract in `specs/001-industrial-statistical-hardening/contracts/dashboard-artifacts.schema.json`
- [ ] T018 Draft clean-room workflow in `specs/001-industrial-statistical-hardening/quickstart.md`
- [ ] T019 Run `/speckit.clarify` on unresolved research items and update `spec.md`, `research.md`, and `plan.md`
- [ ] T020 Re-run the Constitution Check in `specs/001-industrial-statistical-hardening/plan.md`; block implementation on any unresolved non-negotiable gate

**Checkpoint**: Scientific estimands, data policies and artifact contracts are approved.

---

## Phase 3: User Story 1 - Reproduce a Trustworthy Data Run (Priority: P1) 🎯 MVP

**Goal**: A clean checkout runs the declared source reproducibly and emits auditable artifacts.

**Independent Test**: Run the quickstart in an isolated environment, execute an
explicit synthetic smoke run and real-source validation, and verify source identity,
cleaning counts, hashes, configuration, and deterministic artifact manifests.

### Tests for User Story 1

- [ ] T021 [P] [US1] Add failing source-schema, workbook-sheet/header, and malformed-input tests in `tests/contract/test_data_source_contract.py`
- [ ] T022 [P] [US1] Add failing cancellation, return, duplicate, null-ID, invalid-price, and date-policy tests in `tests/unit/test_cleaning_policy.py`
- [ ] T023 [P] [US1] Add failing explicit-source and no-silent-fallback tests in `tests/integration/test_source_selection.py`
- [ ] T024 [P] [US1] Add failing run-manifest completeness, hashing, determinism, and simulated-label tests in `tests/contract/test_run_manifest.py`

### Implementation for User Story 1

- [ ] T025 [P] [US1] Implement dataframe and source contracts in `src/cip/data/contracts.py`
- [ ] T026 [US1] Implement explicit `.xlsx`/documented-CSV ingestion and sheet/header mapping in `src/cip/data/loader.py`
- [ ] T027 [US1] Implement audited return, cancellation, duplicate, missing-ID, price, and date policies in `src/cip/data/loader.py`
- [ ] T028 [P] [US1] Enhance synthetic generation with declared latent customer preferences, product categories, stable prices, and simulation metadata in `src/cip/data/generate.py`
- [ ] T029 [P] [US1] Implement hashing, run IDs, source identity, and manifest writing in `src/cip/data/provenance.py`
- [ ] T030 [US1] Add explicit source/configuration options and refusal to guess in `src/cip/config.py` and `src/cip/cli.py`
- [ ] T031 [US1] Integrate contracts and manifest emission into `src/cip/pipeline.py`
- [ ] T032 [US1] Update `scripts/run_pipeline.py` and `Makefile` to use the explicit CLI and isolated interpreter
- [ ] T033 [US1] Create data audit notebook `notebooks/00_data_audit_and_problem_definition.ipynb` using `cip` imports only
- [ ] T034 [US1] Add dataset attribution, source preparation, simulation warning, and cleaning policy to `README.md` and `docs/data-dictionary.md`

**Checkpoint**: US1 is independently releasable as a trustworthy analytical-data MVP.

---

## Phase 4: User Story 2 - Evaluate Churn Decisions Without Leakage (Priority: P2)

**Goal**: Produce a locked temporal churn evaluation and honest decision policy.

**Independent Test**: Inspect snapshot boundaries, train/validation/test roles,
locked threshold, calibrated test predictions, meaningful baselines and final-test
intervals without reading internal implementation details.

### Tests for User Story 2

- [ ] T035 [P] [US2] Add failing feature/label-boundary, incomplete-horizon, one-class, sparse-snapshot, and final-test-lock tests for the default 90-day churn label in `tests/unit/test_churn_snapshots.py` (FR-007)
- [ ] T036 [P] [US2] Add failing calibration and metric-precondition tests in `tests/unit/test_churn_metrics.py`
- [ ] T037 [P] [US2] Add failing validation-only threshold and configurable-cost tests in `tests/unit/test_decision_policy.py`
- [ ] T038 [P] [US2] Add failing paired customer/block bootstrap and non-independent-fold rejection tests in `tests/unit/test_uncertainty.py`
- [ ] T039 [US2] Add end-to-end temporal evaluation contract test in `tests/integration/test_churn_evaluation.py`

### Implementation for User Story 2

- [ ] T040 [P] [US2] Implement rolling as-of snapshot construction with a default 90-day label horizon and spacing ≥ horizon in `src/cip/scoring/churn_dataset.py` (FR-007, research R3)
- [ ] T041 [P] [US2] Implement temporal role assignment and locked-test guard in `src/cip/evaluation/temporal.py`
- [ ] T042 [US2] Refactor reusable model construction and calibration in `src/cip/scoring/churn_model.py` and `src/cip/evaluation/calibration.py`
- [ ] T043 [P] [US2] Implement no-skill, recency-only, and business-rule baselines in `src/cip/scoring/churn_model.py`
- [ ] T044 [P] [US2] Implement ROC-AUC, PR-AUC, Brier, log-loss, calibration and decision metrics in `src/cip/evaluation/metrics.py`
- [ ] T045 [P] [US2] Implement dependence-aware paired bootstrap selected by research in `src/cip/evaluation/bootstrap.py`
- [ ] T046 [US2] Implement validation-only threshold selection minimising a **margin-based expected net cost** (per-customer offer cost vs expected retained gross margin; derived, not asserted 5:1), the locked policy, and a ratio sensitivity comparator in `src/cip/scoring/decision_policy.py`; add the `offer_cost`/`expected_retained_margin` fields to `src/cip/config.py` and describe outputs as a prioritisation heuristic (FR-012, research R4)
- [ ] T047 [US2] Replace fold-level t-test and fold-score bootstrap usage in `src/cip/evaluation/stats.py` and `src/cip/pipeline.py`
- [ ] T048 [US2] Persist predictions, calibration, baseline, policy, interval, population and limitation artifacts in `src/cip/artifacts.py`
- [ ] T049 [US2] Create executable research notebook `notebooks/03_churn_temporal_evaluation.ipynb`
- [ ] T050 [US2] Create decision-policy notebook `notebooks/05_statistical_comparison_and_decision_policy.ipynb`

**Checkpoint**: Churn output is predictive evidence, not causal evidence, and all selection is separated from final testing.

---

## Phase 5: User Story 3 - Demonstrate Useful Product Recommendations (Priority: P3)

**Goal**: Demonstrate future-item ranking value against simple alternatives.

**Independent Test**: Reproduce a temporal next-basket report with identical test
users, baseline comparisons, ranking and coverage metrics, paired intervals,
cold-start behaviour and latency.

### Tests for User Story 3

- [ ] T051 [P] [US3] Add failing future-interaction leakage and eligible-user tests in `tests/unit/test_recommendation_split.py`
- [ ] T052 [P] [US3] Add failing random, popularity, co-occurrence and cold-start baseline tests in `tests/unit/test_recommendation_baselines.py`
- [ ] T053 [P] [US3] Add failing Recall@10, NDCG@10, MAP@10, coverage, popularity and precondition tests (default reporting cutoff K=10) in `tests/unit/test_recommendation_metrics.py`
- [ ] T054 [P] [US3] Add failing distance-to-score validity and sparse-matrix tests in `tests/unit/test_recommender.py`
- [ ] T055 [US3] Add end-to-end recommendation artifact contract test in `tests/integration/test_recommendation_evaluation.py`

### Implementation for User Story 3

- [ ] T056 [P] [US3] Implement leave-last-basket-out temporal construction (hold out each eligible customer's final invoice; eligible = ≥2 invoices; train on prior interactions) in `src/cip/action/evaluation.py` (FR-014, research R6)
- [ ] T057 [P] [US3] Implement random, popularity, co-occurrence and cold-start baselines in `src/cip/action/baselines.py`
- [ ] T058 [US3] Refactor item-neighbour fitting to sparse data and valid metric-specific scoring in `src/cip/action/recommender.py`
- [ ] T059 [P] [US3] Implement ranking (Recall/NDCG/MAP at default K=10), coverage, popularity, latency and paired-effect metrics in `src/cip/action/evaluation.py`; set the reporting cutoff to K=10 and `RunConfig.recommendation_k` default accordingly (FR-016, research R6)
- [ ] T060 [US3] Add recommendation evaluations and versioned artifacts to `src/cip/pipeline.py` and `src/cip/artifacts.py`
- [ ] T061 [US3] Return product name, score, explanation, fallback status and run identity from `src/cip/action/recommender.py`
- [ ] T062 [US3] Create executable notebook `notebooks/04_recommender_temporal_evaluation.ipynb`

**Checkpoint**: Recommendations have measurable temporal utility or are explicitly reported as not beating baselines.

---

## Phase 6: User Story 4 - Interpret Retention and Segments Honestly (Priority: P4)

**Goal**: Correct cohort censoring, revenue naming, cluster selection and labels.

**Independent Test**: Validate a dense cohort grid and mature-cohort summaries, then
reproduce cluster-count evidence and resampling stability with neutral labels.

### Tests for User Story 4

- [ ] T063 [P] [US4] Add failing zero-activity versus censored cohort-cell tests in `tests/unit/test_cohort_grid.py`
- [ ] T064 [P] [US4] Add failing mature-cohort summary and retention-definition tests in `tests/unit/test_retention_metrics.py`
- [ ] T065 [P] [US4] Add failing gap selection, bootstrap stability, seed sensitivity, minimum-size and neutral-label tests, including the mean ARI ≥ 0.75 gate for rule-based labels, in `tests/unit/test_segmentation_evaluation.py` (FR-021, SC-008)
- [ ] T066 [P] [US4] Add failing prohibition of unsupported LTV terminology in `tests/test_documentation_claims.py`

### Implementation for User Story 4

- [ ] T067 [US4] Rewrite dense observable/censored cohort SQL in `sql/cohort_retention.sql`
- [ ] T068 [P] [US4] Rename `sql/ltv.sql` to `sql/cumulative_customer_revenue.sql` and update `src/cip/sql_layer/analytics.py`
- [ ] T069 [P] [US4] Implement correct gap uncertainty/selection and multi-criterion evidence in `src/cip/segmentation/kmeans_segments.py`
- [ ] T070 [P] [US4] Implement bootstrap and seed stability metrics (mean ARI over ≥100 resamples) and the ARI ≥ 0.75 label-eligibility gate in `src/cip/segmentation/stability.py` (FR-021, SC-008, research R8)
- [ ] T071 [US4] Replace automatic marketing names with neutral IDs and explicit optional label rules in `src/cip/segmentation/kmeans_segments.py`
- [ ] T072 [US4] Add retention and segmentation artifacts to `src/cip/pipeline.py` and `src/cip/artifacts.py`
- [ ] T073 [US4] Create `notebooks/01_cohort_retention_and_censoring.ipynb`
- [ ] T074 [US4] Create `notebooks/02_segmentation_selection_and_stability.ipynb`

**Checkpoint**: Descriptive analytics are complete, censoring-aware and free of unsupported behavioural names.

---

## Phase 7: User Story 5 - Review the Project as an Industrial Case Study (Priority: P5)

**Goal**: Deliver a reviewer-friendly dashboard, evidence chain, notebooks and business case.

**Independent Test**: A new reviewer completes the clean quickstart, opens cached
artifacts, traces all claims, and understands assumptions and limitations without
consulting the development team.

### Tests for User Story 5

- [ ] T075 [P] [US5] Add failing missing/stale/incompatible artifact and no-refit dashboard tests in `tests/integration/test_dashboard_artifacts.py`
- [ ] T076 [P] [US5] Add failing claim-registry completeness, placeholder, and **real-data-headline-gating** tests (any claim marked `is_simulation=true` MUST NOT be a headline/business claim) in `tests/contract/test_claim_registry.py` (FR-006)
- [ ] T077 [P] [US5] Add clean-kernel, no-duplicated-production-logic notebook checks in `tests/integration/test_notebooks.py`
- [ ] T078 [P] [US5] Add dashboard performance and recommendation-latency checks in `tests/performance/test_dashboard.py`

### Implementation for User Story 5

- [ ] T079 [P] [US5] Implement versioned artifact loading and compatibility checks in `src/cip/artifacts.py`
- [ ] T080 [US5] Refactor `app/dashboard.py` to cache artifacts and remove interactive model fitting
- [ ] T081 [US5] Add run provenance, simulation banners, uncertainty, evidence links and limitations to `app/dashboard.py`
- [ ] T082 [US5] Add customer context, recommendation explanations, baselines and fallback status to `app/dashboard.py`
- [ ] T083 [US5] Add mature cohort views, neutral segment evidence and decision-cost sensitivity to `app/dashboard.py`
- [ ] T084 [P] [US5] Create machine-readable claim registry in `docs/claims.json`, carrying `data_source`/`is_simulation` per claim and enforcing that headline/business claims are backed only by the real UCI run (`is_simulation=false`); synthetic-backed entries are demo-only (FR-006, FR-030)
- [ ] T085 [US5] Replace placeholders and unsupported claims in `docs/business_recommendations.md` using claim-registry evidence
- [ ] T086 [US5] Expand architecture, methodology, results, limitations, privacy, reproducibility and screenshots in `README.md`
- [ ] T087 [US5] Create executable notebook `notebooks/06_executive_case_study.ipynb`
- [ ] T088 [US5] Remove `scripts/verify_core.py` after its valid checks are represented in automated tests and notebooks

**Checkpoint**: All five user stories are independently demonstrable and integrated.

---

## Phase 8: Release Validation and Polish

**Purpose**: Verify scientific, engineering and Spec Kit completion gates.

- [ ] T089 [P] Run Ruff, mypy, full pytest, contract and notebook checks; record results in `specs/001-industrial-statistical-hardening/release-evidence.md`
- [ ] T090 [P] Execute synthetic and real-data pipelines twice and verify deterministic manifests/artifact compatibility in `specs/001-industrial-statistical-hardening/release-evidence.md`
- [ ] T091 [P] Benchmark pipeline, dashboard and recommendation latency on the reference machine and record results in `specs/001-industrial-statistical-hardening/release-evidence.md`
- [ ] T092 Perform rendered visual QA of all notebooks and dashboard pages; record screenshots and defects in `specs/001-industrial-statistical-hardening/release-evidence.md`
- [ ] T093 Execute every step in `specs/001-industrial-statistical-hardening/quickstart.md` from a clean environment
- [ ] T094 Run `/speckit.analyze` and resolve every critical cross-artifact inconsistency
- [ ] T095 Complete `specs/001-industrial-statistical-hardening/checklists/quality.md` with linked evidence
- [ ] T096 Confirm no P0 audit finding, unresolved placeholder, invalid statistical claim, or constitution violation remains; mark `spec.md` Ready for Release

---

## Dependencies & Execution Order

### Phase Dependencies

- Phase 1 has no implementation dependency.
- Phase 2 depends on the Spec Kit structure and blocks modelling work.
- US1 depends on Phase 2 and establishes data/provenance foundations.
- US2, US3 and US4 depend on US1 contracts but can proceed in parallel after US1.
- US5 depends on the artifact contracts and completed outputs of US2-US4.
- Release validation depends on all selected user stories.

### Parallel Team Strategy

After Phases 1-3:

- Member A: cohort/data contracts and US4 retention tasks.
- Member B: US4 segmentation selection and stability.
- Member C: US2 churn and decision-policy evaluation.
- Member D: US3 recommendation and ranking evaluation.
- Member E: uncertainty utilities, notebook validation, artifacts and claim registry.
- Integration is shared; one owner reviews temporal boundaries and one independent
  reviewer signs off statistical claims.

### MVP Strategy

1. Complete Phases 1 and 2.
2. Complete US1 and stop for a clean-room provenance demonstration.
3. Add US2 as the first predictive evidence slice.
4. Add US3 and US4 independently.
5. Integrate the dashboard and case-study layer only after evidence contracts stabilize.

## Notes

- `[P]` indicates different files or otherwise safe parallel work.
- Tests must fail for the intended reason before behavioural implementation.
- A statistically negative result is an acceptable project result; hiding it is not.
- Do not tune against the locked final-test period.
- Do not copy production algorithms into notebooks.
- Commit after each task or coherent red-green-refactor group.
