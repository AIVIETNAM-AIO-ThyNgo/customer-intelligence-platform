# Release Quality Checklist: Industrial and Statistical Hardening

**Purpose**: Validate requirement completeness and release evidence for industrial,
statistical, research, user-experience, and Spec Kit quality gates.
**Created**: 2026-08-02
**Feature**: [Industrial and Statistical Hardening](../spec.md)

**Note**: Complete each item with a link to automated output, an artifact, a
notebook section, or a documented exception approved under the constitution.

## Spec Kit Consistency

- [ ] CHK001 Constitution contains no unresolved template placeholders.
- [ ] CHK002 Specification describes what and why without prescribing the implementation stack.
- [ ] CHK003 Every user story has priority, independent test and acceptance scenarios.
- [ ] CHK004 Every functional requirement maps to at least one task and verification method.
- [ ] CHK005 Every success criterion is measurable and has identified evidence.
- [ ] CHK006 Plan contains completed pre- and post-design Constitution Checks.
- [ ] CHK007 `/speckit.analyze` reports no unresolved critical inconsistency.

## Reproducibility and Provenance

- [ ] CHK008 Clean setup imports the current checkout and no other installed copy.
- [ ] CHK009 Dependency versions are locked and CI uses the lockfile.
- [ ] CHK010 Data source is explicit; absence of a source cannot silently select one.
- [ ] CHK011 Run manifest satisfies the published schema and contains all FR-004 fields.
- [ ] CHK012 Repeated runs with identical inputs/configuration reproduce declared deterministic artifacts.
- [ ] CHK013 Synthetic outputs are visibly labelled in manifests, notebooks, dashboard and documents.
- [ ] CHK014 Quickstart succeeds from a clean environment without undocumented steps.

## Data Integrity

- [ ] CHK015 Official dataset format, licence, citation, sheets, headers and checksum procedure are documented.
- [ ] CHK016 Return, cancellation, duplicate, missing-ID, invalid-price and invalid-date policies have tests and audit counts.
- [ ] CHK017 Net and gross revenue semantics are unambiguous in code, SQL and documentation.
- [ ] CHK018 Data contracts reject malformed schemas with actionable errors.
- [ ] CHK019 Published customer identifiers are synthetic or pseudonymised.

## Churn Experimental Validity

- [ ] CHK020 Churn estimand, population, feature cutoff, label horizon and censoring policy are explicit.
- [ ] CHK021 Feature timestamps precede label windows for every evaluated record.
- [ ] CHK022 Train, calibration/validation and final-test roles are temporally separated and recorded.
- [ ] CHK023 Final-test labels cannot influence features, models, calibration or threshold selection.
- [ ] CHK024 Candidate is compared with no-skill, recency-only and business-rule baselines.
- [ ] CHK025 Final-test report includes ROC-AUC, PR-AUC, Brier score, log loss and calibration evidence.
- [ ] CHK026 Locked-policy report includes confusion quantities, expected cost, capacity and cost sensitivity.
- [ ] CHK027 Probability language is supported by calibration evidence.
- [ ] CHK028 Propensity outputs are not described as causal uplift or guaranteed retention response.

## Statistical Inference

- [ ] CHK029 Every interval and test states the estimand, sampling unit and dependence assumptions.
- [ ] CHK030 No naïve paired t-test treats overlapping CV folds as independent replicates.
- [ ] CHK031 No interval is formed by naïvely bootstrapping a handful of correlated fold scores.
- [ ] CHK032 Model comparisons report effect size and interval in addition to any p-value.
- [ ] CHK033 Multiple comparisons or exploratory analyses are identified and handled transparently.
- [ ] CHK034 Small or inadequate samples yield an honest insufficiency result rather than forced inference.

## Recommendation Validity

- [ ] CHK035 Recommendation train/test construction prevents future-interaction leakage.
- [ ] CHK036 Candidate and all baselines use the same eligible evaluation users.
- [ ] CHK037 Report includes Recall@K, NDCG@K, MAP@K, coverage, popularity bias and latency.
- [ ] CHK038 Recommendation lift has paired practical effect sizes and justified uncertainty.
- [ ] CHK039 Cold-start and sparse-user policies are documented and tested.
- [ ] CHK040 Every supported distance metric has a valid documented scoring transformation.
- [ ] CHK041 Synthetic preference structure is documented when simulation is used for recommender tests.

## Retention, Revenue and Segmentation

- [ ] CHK042 Cohort grid distinguishes observed zero activity from censored/unavailable follow-up.
- [ ] CHK043 Retention definition and mature-cohort comparison policy are explicit.
- [ ] CHK044 Historical cumulative revenue is not called LTV without a future-value estimand.
- [ ] CHK045 Cluster selection includes silhouette, correct gap evidence, stability, size and interpretability.
- [ ] CHK046 Cluster stability is reported over documented resamples and seeds.
- [ ] CHK047 Neutral cluster IDs remain available and display names follow explicit rules.
- [ ] CHK048 Business actions are not inferred from cluster names alone.

## Engineering and Testing

- [ ] CHK049 Unit tests cover empty inputs, one-class targets, invalid cutoffs, missing artifacts and determinism.
- [ ] CHK050 Contract tests cover data, manifests, evaluations and dashboard artifacts.
- [ ] CHK051 Integration tests cover each independently testable user story.
- [ ] CHK052 CI passes pytest, Ruff, mypy, notebook execution and artifact-contract checks.
- [ ] CHK053 Dashboard loads versioned artifacts and does not fit models during normal interaction.
- [ ] CHK054 Missing, stale or incompatible artifacts fail safely with actionable messages.
- [ ] CHK055 Performance goals are measured on the documented reference machine.
- [ ] CHK056 Logs contain run and artifact identity without exposing sensitive identifiers.

## Notebooks and Research Communication

- [ ] CHK057 All seven notebooks execute top-to-bottom from clean kernels.
- [ ] CHK058 Notebooks import production modules and contain no duplicated production algorithms.
- [ ] CHK059 Each notebook states question, estimand/hypothesis, data, method, assumptions, results, diagnostics, limitations and conclusion.
- [ ] CHK060 Figures identify population, time window, units and uncertainty where applicable.
- [ ] CHK061 Negative or inconclusive results are retained and explained.
- [ ] CHK062 Rendered notebooks have no clipped output, hidden failure or stale execution order.

## Dashboard and Business Usefulness

- [ ] CHK063 Dashboard identifies source, run, artifact versions and simulated/real status.
- [ ] CHK064 Churn flags show threshold assumptions, uncertainty, limitations and non-causal warning.
- [ ] CHK065 Recommendations show product name, score, explanation, baseline context and fallback status.
- [ ] CHK066 Cohort views expose follow-up maturity and censoring.
- [ ] CHK067 Segment views show defining feature evidence and stability, not arbitrary names alone.
- [ ] CHK068 Every headline claim links to a claim-registry entry and reproducible artifact.
- [ ] CHK069 Business document contains no placeholders or unsupported superlatives.
- [ ] CHK070 A new reviewer can complete the primary journey using only README and quickstart.

## Release Gate

- [ ] CHK071 No P0 audit issue remains open.
- [ ] CHK072 No constitution violation lacks an approved, time-bounded exception.
- [ ] CHK073 Release evidence records clean-room, real-data, synthetic, performance and visual-QA results.
- [ ] CHK074 Specification status is updated from Draft only after all mandatory evidence is linked.

## Notes

- Check items off as completed: `[x]`.
- Record evidence beside each item rather than relying on verbal confirmation.
- If a statistical claim cannot be supported, narrow or remove the claim; do not
  mark the checklist complete through wording alone.
