# Feature Specification: Industrial and Statistical Hardening

**Feature Branch**: `001-industrial-statistical-hardening`

**Created**: 2026-08-02

**Status**: Draft

**Input**: User description: "Convert the technical and statistical assessment
of the Customer Intelligence Platform into Spec Kit artifacts so the project can
be developed and finalised as a credible industrial and research portfolio case."

## Clarifications

### Session 2026-08-03

- Q: Which data source must back the portfolio's headline claims (retention, churn, recommender)? → A: The real UCI Online Retail II dataset only; synthetic data is restricted to CI smoke tests and offline demos and may never back a headline or business claim.
- Q: How is the churn label defined (days with no purchase after the feature cutoff)? → A: 90 days — a customer with no purchase in the 90 days after the feature cutoff is labelled churned (default horizon; configurable).
- Q: How is the recommender evaluated on a temporal holdout, and at what K? → A: Leave-last-basket-out (each eligible customer's final invoice is the held-out target; train on all prior interactions), ranking metrics reported at K=10.
- Q: What default cost does the churn decision threshold minimise (replacing the 5:1 ratio)? → A: A margin-based expected net cost derived from a documented per-customer offer cost and expected retained gross margin; the effective ratio is derived, not asserted, and the output is described as a prioritisation heuristic, not "optimal".
- Q: What mean ARI counts as a "stable enough" segmentation eligible for rule-based labels? → A: Mean ARI ≥ 0.75 across at least 100 resamples and multiple seeds; below that, ship neutral cluster IDs plus an explicit instability statement.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Reproduce a Trustworthy Data Run (Priority: P1)

As a developer or reviewer, I can run the project from a clean checkout, choose
the data source explicitly, inspect how raw records were cleaned, and trace every
output to its source data and configuration.

**Why this priority**: No statistical or business result is credible if the code
can import another checkout, silently change its data source, or conceal cleaning
decisions.

**Independent Test**: On a machine without an editable installation of another
copy, follow the quickstart, run the synthetic pipeline and the real-data
validation path, and verify that each run produces a complete provenance manifest
and deterministic artifacts.

**Acceptance Scenarios**:

1. **Given** a clean checkout, **When** the documented setup and test commands run,
   **Then** the current repository is imported and all required quality checks pass.
2. **Given** no data-source option, **When** a pipeline run is requested, **Then**
   the system refuses to guess between real and synthetic data and explains the
   valid choices.
3. **Given** a supported real dataset, **When** it is ingested, **Then** the run
   records source hash, schema, date range, exclusions, cancellations, returns,
   duplicates, and row counts before and after cleaning.
4. **Given** synthetic data, **When** results are displayed or exported, **Then**
   they are visibly labelled as simulated and not evidence of real behaviour.

---

### User Story 2 - Evaluate Churn Decisions Without Leakage (Priority: P2)

As a data scientist or statistics reviewer, I can inspect a temporally valid churn
experiment in which model fitting, calibration, threshold selection, and final
testing are separated, with meaningful baselines and uncertainty estimates.

**Why this priority**: The current in-sample threshold, random cross-validation,
and fold-level t-test make the main predictive and business claims unreliable.

**Independent Test**: Execute the churn evaluation notebook and pipeline stage,
verify snapshot boundaries, confirm the final period was not used for selection,
and reproduce discrimination, calibration, decision-cost, effect-size, and
confidence-interval outputs.

**Acceptance Scenarios**:

1. **Given** dated transactions, **When** churn datasets are constructed, **Then**
   all features precede labels and train, validation, and final-test roles are
   explicit and auditable.
2. **Given** candidate and meaningful baseline predictions, **When** evaluation
   runs, **Then** it reports ROC-AUC, PR-AUC, Brier score, log loss, calibration,
   decision cost, sample sizes, effect sizes, and justified confidence intervals.
3. **Given** a business cost scenario, **When** a threshold is selected, **Then**
   only validation data influence the threshold and final-test performance is
   reported at the locked threshold.
4. **Given** only observational transaction data, **When** retention actions are
   proposed, **Then** the output states that propensity is not treatment effect.

---

### User Story 3 - Demonstrate Useful Product Recommendations (Priority: P3)

As a customer-success analyst or technical reviewer, I can request product
recommendations and see evidence that they predict later customer behaviour better
than simple alternatives, including performance for sparse and cold-start cases.

**Why this priority**: Returning unowned stock codes proves code execution, not
recommendation usefulness.

**Independent Test**: Run a temporal next-basket evaluation and verify candidate,
popularity, random, and co-occurrence baselines on the same eligible users, with
paired uncertainty and ranking/coverage metrics.

**Acceptance Scenarios**:

1. **Given** a temporal recommendation cutoff, **When** the system recommends
   products, **Then** no future interaction is present in its training features.
2. **Given** eligible test customers, **When** candidate and baseline recommenders
   are compared, **Then** Recall@K, NDCG@K, MAP@K, catalogue coverage, popularity
   bias, latency, and uncertainty are reported.
3. **Given** an unknown or history-free customer, **When** recommendations are
   requested, **Then** a documented cold-start policy is applied.
4. **Given** a recommendation, **When** it is displayed, **Then** product name,
   score, explanation, source run, and limitations are available.

---

### User Story 4 - Interpret Retention and Segments Honestly (Priority: P4)

As an analyst, I can examine mature cohort retention and stable customer groups
without mistaking missing follow-up for zero retention or arbitrary monetary ranks
for behavioural labels.

**Why this priority**: Cohort censoring and misleading segment names can direct
business users toward invalid actions even when the code is functioning.

**Independent Test**: Generate a complete cohort-age grid, verify mature-cohort
comparisons, and rerun segmentation stability analyses across resamples and seeds.

**Acceptance Scenarios**:

1. **Given** cohorts with different follow-up lengths, **When** retention is
   summarized, **Then** observable, censored, zero-activity, and unavailable cells
   are distinguishable.
2. **Given** candidate cluster counts, **When** selection is performed, **Then**
   silhouette, a correctly applied gap procedure, stability, size, and business
   interpretability are reported together.
3. **Given** fitted clusters, **When** labels are assigned, **Then** neutral IDs are
   retained and any human-readable names follow explicit reviewable rules.
4. **Given** cumulative historical revenue, **When** it is presented, **Then** it
   is not called lifetime value unless a future-value definition is implemented.

---

### User Story 5 - Review the Project as an Industrial Case Study (Priority: P5)

As an interviewer, engineer, or business stakeholder, I can navigate a dashboard,
notebooks, and documentation that explain the problem, architecture, assumptions,
experiments, uncertainty, decisions, limitations, and reproducibility without
reading source code first.

**Why this priority**: The project must communicate technical and statistical
judgment, not merely expose model outputs.

**Independent Test**: A new reviewer follows the quickstart, opens the dashboard
and executed notebooks, traces every headline claim to an artifact, and completes
the primary review journey without undocumented knowledge.

**Acceptance Scenarios**:

1. **Given** completed artifacts, **When** the dashboard opens, **Then** it loads
   versioned artifacts rather than refitting models during interaction.
2. **Given** a headline claim, **When** a reviewer follows its evidence link,
   **Then** metric definition, dataset, time window, baseline, uncertainty, run ID,
   and limitation are available.
3. **Given** a notebook, **When** it runs from a clean kernel, **Then** it imports
   production modules, runs top-to-bottom, and contains Markdown interpretation.
4. **Given** a business recommendation, **When** evidence is insufficient or
   causal impact is unknown, **Then** the recommendation is qualified accordingly.

### Edge Cases

- The dataset is missing, inaccessible, malformed, or has unexpected sheet/header names.
- A cutoff produces no customers, one target class, too few positive outcomes, or
  incomplete label follow-up.
- A cohort has no activity in an observable month or has not yet reached that age.
- Transactions contain cancellations, returns, duplicate lines, null identifiers,
  negative prices, impossible dates, or mixed identifier formats.
- A requested cluster count is invalid, produces singleton clusters, or is unstable.
- A recommendation metric is undefined because no eligible test users or relevant
  future items exist.
- A customer is new, unknown, extremely sparse, or already owns most of the catalogue.
- A confidence interval cannot be estimated reliably at the available sample size.
- An artifact is missing, stale, incompatible with the current schema, or produced
  by a different data source.
- Two repository copies are installed or discoverable by Python.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The system MUST require an explicit real or synthetic data source.
- **FR-002**: The system MUST validate source format and schema before analysis.
- **FR-003**: The system MUST support the officially distributed Online Retail II
  workbook or a documented checksum-verified conversion.
- **FR-004**: The system MUST record data source, hash, schema version, row counts,
  date range, cleaning exclusions, configuration, seeds, code version, and artifact
  versions in a run manifest.
- **FR-005**: The system MUST report cancellation, return, duplicate, missing-ID,
  invalid-price, and invalid-date handling separately.
- **FR-006**: The system MUST visibly distinguish simulated from real-data results,
  and MUST compute every headline and business claim from the real UCI Online Retail II
  dataset only; synthetic data is restricted to CI smoke tests and offline demos and
  MUST NOT back a headline claim.
- **FR-007**: The system MUST construct churn features strictly before each label window,
  using a default churn label of no purchase within 90 days after the feature cutoff
  (the horizon is configurable, but 90 days is the reported default).
- **FR-008**: The system MUST keep model fitting, calibration, threshold selection,
  and final testing in documented, non-conflicting evaluation roles.
- **FR-009**: The system MUST include a recency-only or business-rule churn baseline
  in addition to a no-skill reference.
- **FR-010**: The system MUST report discrimination, calibration, decision, sample-
  size, effect-size, and uncertainty outputs for churn models.
- **FR-011**: The system MUST select decision thresholds without using final-test labels.
- **FR-012**: The system MUST support configurable and documented decision-cost scenarios,
  with a default that minimises expected net cost derived from a documented per-customer
  offer cost and expected retained gross margin (a derived, not asserted, effective ratio),
  and MUST describe the resulting flags as a prioritisation heuristic rather than an optimal policy.
- **FR-013**: The system MUST state that churn propensity is not intervention uplift.
- **FR-014**: The system MUST evaluate recommendations with a leave-last-basket-out
  temporal holdout: each eligible customer's final invoice is the held-out target and
  training uses only prior interactions.
- **FR-015**: The system MUST compare recommendations with random, popularity, and
  simple co-occurrence baselines on identical eligible users.
- **FR-016**: The system MUST report ranking quality at K=10 (the default reporting
  cutoff), coverage, popularity bias, cold-start behaviour, latency, practical effect
  size, and justified uncertainty.
- **FR-017**: Distance-specific recommendation scoring MUST have a documented valid
  interpretation for every supported metric.
- **FR-018**: The system MUST build a complete observable cohort-age grid and
  distinguish zeros from censored or unavailable cells.
- **FR-019**: The system MUST define the retention measure used and restrict
  cross-cohort summaries to comparable follow-up where required.
- **FR-020**: Cluster selection MUST combine internal fit, correctly implemented gap
  evidence, resampling stability, cluster size, and interpretability.
- **FR-021**: Cluster labels MUST remain neutral unless explicit labelling rules are met
  AND segmentation stability reaches mean ARI ≥ 0.75 across at least 100 resamples and
  multiple seeds; otherwise neutral IDs and an explicit instability statement are shipped.
- **FR-022**: Historical cumulative revenue MUST not be called lifetime value.
- **FR-023**: The dashboard MUST read versioned artifacts and MUST NOT fit models
  during ordinary user interaction.
- **FR-024**: The dashboard MUST expose run identity, uncertainty, limitations, and
  relevant explanations with each decision-support output.
- **FR-025**: Production logic MUST remain in tested modules; explanatory notebooks
  MUST import those modules rather than duplicate them.
- **FR-026**: Every notebook MUST execute top-to-bottom from a clean kernel.
- **FR-027**: The project MUST provide an isolated, locked, one-command setup and
  validation workflow.
- **FR-028**: Automated checks MUST detect imports from a different checkout.
- **FR-029**: Automated tests MUST cover invalid schemas, temporal boundaries,
  one-class targets, empty datasets, missing artifacts, determinism, and metric
  preconditions.
- **FR-030**: Every published headline claim MUST link to its evidence artifact.

### Key Entities

- **Data Source**: Explicit real or synthetic input with identity, location,
  licence, checksum, schema, and declared usage constraints.
- **Transaction**: A dated customer-product event including invoice, quantity,
  price, return/cancellation status, and derived net revenue.
- **Observation Snapshot**: A feature cutoff, label window, eligible population,
  and assigned train/validation/test role.
- **Run Manifest**: Immutable provenance connecting code, data, configuration,
  outputs, metrics, and timestamps.
- **Customer Feature Record**: Features computed as of a declared snapshot without
  information from its future.
- **Model Evaluation**: Predictions, metrics, baselines, effect sizes, confidence
  intervals, and evaluation-population metadata.
- **Decision Policy**: Locked threshold, cost assumptions, capacity assumptions,
  validation evidence, and final-test performance.
- **Recommendation Result**: Ranked product, score, explanation, model/run identity,
  and cold-start/fallback status.
- **Cohort Cell**: Cohort age with active count, eligible cohort size, observability
  status, retention definition, and uncertainty where reported.
- **Segment Assignment**: Neutral cluster ID, feature snapshot, method version,
  stability evidence, and optional rule-based display label.
- **Evidence Claim**: Human-readable statement linked to a run, metric, population,
  uncertainty estimate, assumptions, and limitations.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A clean checkout completes setup, tests, pipeline smoke run, and
  notebook validation with one documented command sequence and imports only itself.
- **SC-002**: 100% of pipeline runs produce a manifest containing every FR-004 field.
- **SC-003**: 100% of synthetic outputs displayed to users are labelled simulated.
- **SC-004**: Automated leakage tests prove no feature timestamp is on or after its
  label-window start and no final-test label influences a selected threshold.
- **SC-005**: Churn reports contain every metric and baseline required by FR-009 and
  FR-010 for an untouched temporal test period of the real dataset, using the 90-day
  churn label.
- **SC-006**: Recommendation reports contain every metric and baseline required by
  FR-015 and FR-016 for a leave-last-basket-out temporal test population of the real
  dataset, with ranking metrics reported at K=10.
- **SC-007**: Every reported confidence interval identifies its resampling unit and
  every model comparison states its estimand and practical effect size.
- **SC-008**: Segment reports include stability across at least 100 documented
  resamples and multiple seeds; rule-based labels appear only when mean ARI ≥ 0.75,
  otherwise the report ships neutral IDs and an explicit statement that the available
  data cannot support a stable segmentation claim.
- **SC-009**: 100% of headline dashboard and business-document claims are linked to
  reproducible evidence with no unresolved placeholders.
- **SC-010**: All seven research notebooks execute from clean kernels and contain
  hypotheses, methods, results, diagnostics, limitations, and conclusions.
- **SC-011**: For the project-scale dataset, cached dashboard pages load in under
  three seconds and an individual recommendation renders in under one second on
  the documented reference machine.
- **SC-012**: No known P0 audit issue remains open at release review.

## Assumptions

- Version 1 is an offline portfolio and teaching system, not a live marketing platform.
- The primary real dataset is UCI Online Retail II under its published licence.
- Historical transactions do not contain intervention assignment or response, so
  causal retention uplift is out of scope and must be stated as unknown.
- Currency conversion and multi-currency accounting are out of scope unless the
  selected source proves they are required.
- The intended scale is approximately one million transaction lines on a single
  developer workstation.
- Customer-facing identifiers in screenshots and committed artifacts are synthetic
  or pseudonymised.
- Production modules remain Python files; notebooks are explanatory research artifacts.
- Cloud deployment, authentication, and real-time event streaming are out of scope
  for this feature.
