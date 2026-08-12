# Customer Intelligence Platform Constitution

## Core Principles

### I. Evidence Before Claims (NON-NEGOTIABLE)
Every product, model, statistical, or business claim MUST be traceable to a named
dataset, population, observation window, metric definition, comparison baseline,
and uncertainty estimate. Synthetic-data results MUST be labelled as simulation
or smoke-test results and MUST NOT be presented as evidence of real customer
behaviour. Documentation and dashboards MUST distinguish descriptive findings,
predictive estimates, causal evidence, and business assumptions. Unsupported
terms such as "validated", "optimal", "lifetime value", and "next-best action"
MUST NOT be used.

### II. Temporal and Statistical Integrity (NON-NEGOTIABLE)
All customer-behaviour evaluations MUST respect time. Model fitting, model
selection, calibration, decision-threshold selection, and final testing MUST use
separate observation periods or otherwise documented non-overlapping roles. The
final test period MUST remain untouched until choices are locked. The unit used
for confidence intervals and hypothesis tests MUST match the intended population
and account for dependence. Fold-level scores from overlapping K-fold training
sets MUST NOT be treated as independent replicates. Results MUST report practical
effect sizes and uncertainty, not significance alone.

### III. Production Library, Research Notebook Separation
Reusable data, analytics, modelling, evaluation, and artifact logic MUST live in
tested Python modules under `src/cip/`. Automated entry points, tests, and the
Streamlit application MUST remain executable `.py` files. Notebooks MUST import
the package and provide hypotheses, explanations, diagnostics, figures, and
interpretation; they MUST NOT become a second copy of production logic. Every
notebook MUST run top-to-bottom from a clean kernel using documented inputs.

### IV. Reproducibility, Provenance, and Test-First Delivery
Every behavioural change MUST start with a failing test or an explicitly recorded
verification case. A clean checkout MUST create an isolated, locked environment
and execute tests without importing another checkout. Each pipeline run MUST emit
a manifest containing source identity, file hash, schema version, row counts,
date range, exclusions, configuration, random seeds, code version, and artifact
versions. Silent switching between synthetic and real data is prohibited.

### V. Decision-Centred and Honest User Experience
The platform MUST help a technical or business user understand what decision an
output supports, why the result was produced, how uncertain it is, and when it
must not be used. Recommendations and risk flags MUST include supporting context,
baseline comparison, limitations, and model/run identity. Segments MUST use
neutral identifiers until labels are assigned using explicit and reviewable
rules. A propensity score MUST NOT be described as treatment effect or proof that
an intervention will work.

## Data, Safety, and Engineering Constraints

- Online Retail II ingestion MUST support the officially distributed workbook or
  a documented, checksum-verified conversion. Dataset attribution and licence
  MUST be recorded.
- Returns, cancellations, missing identifiers, duplicate lines, invalid prices,
  currencies, and observation-window censoring MUST have explicit policies and
  audit counts.
- Customer identifiers MUST be treated as potentially sensitive. Published
  artifacts and screenshots MUST use synthetic or pseudonymised identifiers.
- Dependencies MUST be locked. CI MUST run tests, formatting, linting, type
  checks, notebook execution checks, and artifact-contract tests.
- The default workflow MUST remain offline-capable and complete on a developer
  machine suitable for the Module 02 project scope.
- Complexity beyond a single Python package, local analytical storage, notebooks,
  and one dashboard MUST be justified in `plan.md`.

## Development Workflow and Quality Gates

1. `/speckit.specify` defines independently testable user outcomes without
   selecting implementation technologies.
2. `/speckit.clarify` resolves material uncertainty in data semantics, decision
   costs, target populations, and evaluation windows before planning.
3. `/speckit.plan` documents architecture, statistical design, data contracts,
   and a Constitution Check before implementation.
4. `/speckit.tasks` creates test-first tasks with exact file paths and explicit
   dependencies.
5. `/speckit.analyze` MUST report no critical inconsistency or uncovered
   non-negotiable requirement before `/speckit.implement`.
6. Each user-story checkpoint MUST include automated evidence and a rendered
   notebook or dashboard review where applicable.
7. A release is blocked if claims are not traceable, final-test data influenced a
   choice, notebooks duplicate production logic, or the documented quickstart
   fails in a clean environment.

## Governance

This constitution supersedes local habits and generated task suggestions. Changes
require a documented amendment, rationale, impact analysis, and migration plan.
Major changes that weaken evidence, temporal evaluation, reproducibility, or user
honesty require explicit project-owner approval and a major version increment.
All plans and reviews MUST record constitution compliance. Exceptions MUST be
listed in the plan's Complexity Tracking table and MUST include a removal date.

**Version**: 1.0.0 | **Ratified**: 2026-08-02 | **Last Amended**: 2026-08-02
