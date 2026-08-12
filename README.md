# Customer Intelligence Platform

An evidence-first customer analytics case study built from the UCI Online Retail II transactions. It demonstrates censoring-aware retention, stability-checked behavioural clustering, temporally evaluated and calibrated churn risk, and next-basket recommendations evaluated against a popularity baseline.

The project deliberately reports negative results. On the locked real-data test period, the full churn model is useful but does **not** show a clear AUC improvement over recency alone. The recommender does beat popularity on the same eligible customers. Neither result is causal evidence.

**Contents:** [Results](#verified-real-data-results) · [Architecture](#architecture) · [Documentation](#documentation) · [Install](#install) · [Run end to end](#run-end-to-end) · [Quality gates](#quality-gates) · [Requirements coverage](#requirements-coverage) · [Known gaps](#known-gaps)

## Verified real-data results

Reproduced on 2026-08-12 from run `37fdb6f24685ddd3` over 797,815 cleaned lines and 5,939 identified customers, using the locked temporal test snapshot of 2011-09-10.

| Analysis | Locked result | Uncertainty / comparison |
|---|---:|---|
| Churn ROC-AUC | 0.7713 | Customer bootstrap 95% CI 0.7588–0.7836 |
| Churn PR-AUC | 0.7799 | Test prevalence 0.5690, n = 5,179 |
| Churn Brier score | 0.1954 | ECE (10 bins) 0.0717 |
| Full model vs recency-only AUC | +0.0045 | 95% CI −0.0045 to +0.0139; **inconclusive** |
| Full model vs prevalence AUC | +0.2713 | Prevalence baseline is 0.5000 by construction |
| Recommender NDCG@10 | 0.1176 | Popularity 0.0709, n = 4,255 eligible |
| Recommender paired NDCG@10 lift | +0.0467 | Customer bootstrap 95% CI 0.0413–0.0521 |
| Recommender catalogue coverage | 0.3420 | Mean recommended popularity 0.1218 |
| Selected clusters | 3 | Gap one-SE rule, subject to stability and minimum-size checks |

The headline figures published in [`docs/claims.json`](docs/claims.json) and [`docs/business_recommendations.md`](docs/business_recommendations.md) quote the recommender at **K=5** (NDCG 0.1201 vs 0.0751, lift +0.0449, CI 0.0387–0.0514). Both cutoffs reproduce exactly, but K=10 is the shipped default and the cutoff FR-016 requires, so the table above reports K=10. See [Known gaps](#known-gaps).

Churn figures reproduce to four decimal places against the originally published run. See [`docs/claims.json`](docs/claims.json) for machine-readable traceability.

## Architecture

```text
explicit source -> schema/cleaning audit -> DuckDB analytics
                                      |-> temporal churn train/validation/test
                                      |-> temporal next-basket evaluation
                                      |-> stability-led segmentation
                                      `-> versioned artifacts + manifest
                                                       `-> read-only Streamlit dashboard
```

- `src/cip/data`: source adapters, schema contract, return/cancellation policy, simulation.
- `src/cip/sql_layer` and `sql`: cohort, RFM and cumulative historical revenue analytics.
- `src/cip/scoring`: as-of churn features, calibration and capacity-constrained policy.
- `src/cip/action`: temporal last-basket evaluation, item similarity and popularity fallback.
- `src/cip/segmentation`: gap uncertainty, stability evidence and neutral clusters.
- `src/cip/evaluation`: customer-level metrics and paired bootstrap intervals.
- `src/cip/artifacts.py`: checksum-verified, version-compatible dashboard contract.
- `notebooks`: research narrative; production algorithms remain in `src/cip`.

## Documentation

Full documentation is in [`docs/`](docs/README.md), organised by what you are trying
to do.

| Start here | For |
|---|---|
| [Tutorial: your first run](docs/tutorial-first-run.md) | Never run it before. Environment to dashboard in about fifteen minutes. |
| [How to run on the real UCI data](docs/howto-run-on-real-uci-data.md) | The only path that supports a published claim. |
| [How to tune the contact policy](docs/howto-tune-the-contact-policy.md) | Turning churn scores into a usable outreach list. |
| [How to add a data source](docs/howto-add-a-data-source.md) | Wiring a new source in without breaking the no-fallback rule. |
| [How to monitor drift after deployment](docs/howto-monitor-drift-after-deployment.md) | Feature PSI, flag rate, and calibration decay. |
| [Reference: CLI](docs/reference-cli.md) · [Python API](docs/reference-python-api.md) · [artifacts](docs/reference-artifacts.md) · [SQL layer](docs/reference-sql-layer.md) | Looking something up. |
| [Why evaluation is temporal](docs/explanation-temporal-evaluation.md) · [How uncertainty is estimated](docs/explanation-uncertainty.md) · [Why the dashboard reads locked artifacts](docs/explanation-artifact-contract.md) | Understanding the design choices. |
| [Model card](docs/model_card.md) · [Decision brief](docs/business_recommendations.md) · [`claims.json`](docs/claims.json) | Intended use, recommended decisions, claim traceability. |

## Install

### Prerequisites

| Requirement | Notes |
|---|---|
| macOS or Linux, POSIX shell | The reference machine is arm64 macOS with 16 GB. |
| `git` and `make` | |
| [`uv`](https://docs.astral.sh/uv/) | The only environment manager used. Install once: `curl -LsSf https://astral.sh/uv/install.sh \| sh`, then make sure `~/.local/bin` is on `PATH`. |
| Network access | Needed once, to fetch the interpreter and wheels. Everything after that is offline except the dataset download. |
| ~1 GB disk | Environment plus artifacts. Add 95 MB for the real dataset. |

Python itself is not a prerequisite. The interpreter is pinned to 3.11 in
`.python-version` and fetched by `make setup`.

### One command

```bash
make setup
```

That is `uv python install 3.11` followed by `uv sync --locked --all-extras`. The
`--locked` flag installs the exact versions in `uv.lock` (151 packages) instead of
resolving fresh, so a clean checkout reproduces the environment the evaluation ran
in.

### Confirm the environment

```bash
uv run python --version                       # expect Python 3.11.x
PYTHONPATH=src uv run python -c "import cip, sys; print(cip.__file__)"
```

The second command should print a path inside **this** checkout. If it points
elsewhere, another editable install is shadowing it; rebuild with `make setup` and
use the `PYTHONPATH=src` targets so this copy wins.

To check that the installed dependencies match the lockfile rather than a fresh
resolve:

```bash
uv run python -c "
import importlib.metadata as md, pathlib, re
lock = dict(re.findall(r'\[\[package\]\]\nname = \"([^\"]+)\"\nversion = \"([^\"]+)\"',
                       pathlib.Path('uv.lock').read_text()))
bad = [p for p in ('duckdb','numpy','pandas','scikit-learn','scipy','streamlit')
       if lock.get(p) != md.version(p)]
print('lock mismatch:', bad or 'none')
"
```

### If `make setup` cannot fetch Python 3.11

Behind a proxy that breaks the interpreter download you will see:

```
error: Request failed after 3 retries
  Caused by: Failed to extract archive: cpython-3.11.15-...tar.gz
  Caused by: Connection reset by peer (os error 54)
```

This is the interpreter fetch, not the dependency install. Options, in order of
preference:

1. **Point uv at a Python 3.11 you already have.** `uv sync --locked --all-extras --python /path/to/python3.11`.
2. **Use another 3.11 provider**, for example `brew install python@3.11` or `pyenv install 3.11`, then repeat option 1.
3. **Build on a different interpreter within the supported range.** `pyproject.toml` and `uv.lock` both allow `>=3.11,<3.15`, so `uv sync --locked --all-extras --python 3.14` installs the identical locked dependency set. The test suite passes there. Two caveats: the `mypy` gate does not (see [Known gaps](#known-gaps)), and only 3.11 is the pinned, reference-machine configuration, so record the interpreter you used alongside any result.

`pyproject.toml` sets `native-tls = true` under `[tool.uv]` so uv uses the system
trust store, which is what makes the wheel download work behind a corporate MITM
proxy. On uv 0.11+ that key is deprecated in favour of `system-certs` and prints a
warning; it still functions.

## Run end to end

Three runs, in order: a fast simulated smoke test, the real dataset, then the
dashboard. Timings are wall-clock from the reference machine.

### 1. Quality gates first (about 5 minutes)

```bash
make test          # PYTHONPATH=src uv run pytest --cov=cip --cov-report=term-missing
make check         # ruff check + ruff format --check + mypy
```

`make test` should end with `19 passed`. It takes roughly 4m45s, most of it the
simulation and clustering inside the pipeline test. For what `make check` currently
does and does not pass, see [Quality gates](#quality-gates).

### 2. Simulated smoke run (about 50 seconds)

```bash
make pipeline      # == run_pipeline.py --data-source synthetic --output-dir data/processed
```

```
INFO cip.pipeline starting evidence pipeline source=synthetic output=data/processed
INFO cip.pipeline completed evidence pipeline run_id=7ac358eddd03fea4 artifacts=10
{
  "run_id": "7ac358eddd03fea4",
  "output_dir": "data/processed"
}
```

This writes 11 files: 10 inventoried artifacts plus `manifest.json`, which does not
hash itself. It simulates 1,692 customers and 63,750 lines.

Simulated output is a smoke test. `manifest.is_simulation` is `true`, the dashboard
shows a red banner, and these numbers may never back a claim about real customers.

Expect `chosen_k = 6`, ROC-AUC 0.966 against a recency-only baseline of 0.965, and a
policy that contacts **nobody**: at 80.6% simulated prevalence and a 20% contact
budget, every threshold that flags anyone exceeds capacity. That is the cost rule
working as written, and it is the first thing to check on any run. See
[How to tune the contact policy](docs/howto-tune-the-contact-policy.md).

### 3. Real dataset (about 2m30s)

Download `online_retail_II.xlsx` from the
[UCI dataset page](https://archive.ics.uci.edu/dataset/502/online%2Bretail%2Bii)
into `data/raw/`, then record its checksum:

```bash
mkdir -p data/raw
shasum -a 256 data/raw/online_retail_II.xlsx
```

Verified 2026-08-02:

- UCI archive SHA-256: `572e36277c2390fbfde10664750731e0a86f55e33470d91919085f0408e67bfb`
- Workbook SHA-256: `bcbe73b35f5b7babf197fb0cb983a11f5d9ff929078d4aa53d171b1f2df2e980`
- Citation: Chen, D. (2012), *Online Retail II*, UCI Machine Learning Repository, DOI `10.24432/C5CG6D`.

Run it explicitly. No command switches sources on your behalf:

```bash
PYTHONPATH=src uv run python scripts/run_pipeline.py \
  --data-source uci \
  --input-path data/raw/online_retail_II.xlsx \
  --output-dir data/processed
```

A documented CSV conversion also works (`--input-path data/raw/online_retail_II.csv`).
The run reproduced for this README used a 94.8 MB CSV export of the same two sheets,
SHA-256 `32569a66f3842a82b0d8c4d63b263c5d98a76bde5d1f65c6c01bf457e541d3a9`, giving
identical row counts, populations and churn metrics to the published workbook run.
A conversion changes `input_sha256` and therefore `run_id`, so record which file you
used.

Then confirm the run really used real data:

```bash
uv run python -c "
import json
m = json.load(open('data/processed/manifest.json'))
print('source       ', m['data_source'], '| simulation:', m['is_simulation'])
print('input_sha256 ', m['input_sha256'])
print('rows         ', f\"{m['row_count']:,}\", '| customers', f\"{m['customer_count']:,}\")
print('window       ', m['date_min'], '->', m['date_max'])
print('code_version ', m['code_version'])
print('audit        ', json.dumps(m['cleaning_audit'], indent=2))
"
```

The reproduced run:

```
source        uci | simulation: False
input_sha256  32569a66f3842a82b0d8c4d63b263c5d98a76bde5d1f65c6c01bf457e541d3a9
rows          797,815 | customers 5,939
window        2009-12-01T07:45:00 -> 2011-12-09T12:50:00
audit         {
  "input_rows": 1067371,      "output_rows": 797815,
  "missing_customer_rows": 243007,
  "duplicate_rows": 26478,    "invalid_price_rows": 6207,
  "invalid_date_rows": 0,     "zero_quantity_rows": 0,
  "return_rows": 18390,       "cancellation_rows": 18390
}
```

Non-zero exclusions are the signal that real data arrived; the generator only
produces clean rows. Returns and cancellations are **kept** as signed revenue, not
discarded. The four exclusion counts are computed independently on the source, so
they can overlap and do not sum to `input_rows - output_rows`.

### 4. Read the locked evidence

```bash
uv run python -c "
import json
e = json.load(open('data/processed/evaluation.json'))
c, p, r = e['churn'], e['churn']['locked_policy'], e['recommendation']
print('snapshots       ', c['snapshots'])
print('populations     ', c['populations'])
print('ROC-AUC          %.4f  CI [%.4f, %.4f]' % (c['candidate']['roc_auc'],
      c['roc_auc_interval']['lower'], c['roc_auc_interval']['upper']))
print('vs recency-only  %+.4f CI [%+.4f, %+.4f]' % (c['recency_only_auc_effect']['effect'],
      c['recency_only_auc_effect']['lower'], c['recency_only_auc_effect']['upper']))
print('Brier / ECE      %.4f / %.4f  prevalence %.4f' % (c['candidate']['brier_score'],
      c['candidate']['ece_10'], c['candidate']['prevalence']))
print('policy           threshold %.2f, contacted %d (%.1f%%)' % (p['threshold'],
      p['contacted'], 100 * p['contact_fraction']))
print('threshold set on', c['threshold_selected_on'],
      '| final test used for selection:', c['final_test_used_for_selection'])
print('NDCG@%d           %.4f vs popularity %.4f, lift %+.4f CI [%+.4f, %+.4f]' % (r['k'],
      r['candidate']['ndcg'], r['popularity_baseline']['ndcg'],
      r['paired_effects']['ndcg']['effect'], r['paired_effects']['ndcg']['lower'],
      r['paired_effects']['ndcg']['upper']))
print('clusters        ', e['chosen_k'])
"
```

Reproduced output:

```
snapshots        {'horizon_days': 90, 'test': '2011-09-10T00:00:00', 'train': '2011-01-13T00:00:00', 'validation': '2011-05-13T00:00:00'}
populations      {'test': 5179, 'train': 4322, 'validation': 4767}
ROC-AUC          0.7713  CI [0.7588, 0.7836]
vs recency-only  +0.0045 CI [-0.0045, +0.0139]
Brier / ECE      0.1954 / 0.0717  prevalence 0.5690
policy           threshold 0.88, contacted 302 (5.8%)
threshold set on validation | final test used for selection: False
NDCG@10           0.1176 vs popularity 0.0709, lift +0.0467 CI [+0.0413, +0.0521]
clusters         3
```

The snapshot and population dicts print in `evaluation.json`'s sorted key order,
which is why `test` appears before `train`.

Read the recency comparison before anything else. Its interval spans zero, so seven
extra features did not clearly beat one column. That is the honest result and the
reason the design exists; see
[Why evaluation is temporal](docs/explanation-temporal-evaluation.md).

### 5. Dashboard (read-only)

```bash
make dashboard      # streamlit run app/dashboard.py, serves http://localhost:8501
```

Wait for `You can now view your Streamlit app in your browser.` A cold first start
takes about 90 seconds while Streamlit loads its dependencies; a warm start is about
10 seconds.

The dashboard calls `cip.artifacts.load_bundle`, which checks the schema version,
confirms every inventoried artifact exists, and re-hashes all of them against the
manifest before a single number renders. It never fits a model and never reads raw
transactions. On a real bundle you get a green "Real dataset (UCI Online Retail II)"
banner; on a simulated one, a red simulation error.

It reads `data/processed` only and has no path option, so a run written elsewhere
with `--output-dir` is invisible to it.

To see the contract fail safely, move `data/processed/manifest.json` aside and
reload: you get a warning naming the problem and the command to fix it, not a stale
page. See [Why the dashboard reads locked artifacts](docs/explanation-artifact-contract.md).

### 6. Verify the bundle independently

```bash
PYTHONPATH=src uv run python -c "
from cip.artifacts import load_bundle
b = load_bundle('data/processed')
m = b['manifest']
assert m['data_source'] == 'uci' and not m['is_simulation']
assert m['input_sha256'] and len(m['artifacts']) >= 10
assert b['customers']['customer_id'].str.startswith('cust_').all()
print('verified', m['run_id'], f\"{m['row_count']:,} rows,\", len(m['artifacts']), 'artifacts hashed')
print('customer rows', len(b['customers']), '| clusters', len(b['segments']))
"
```

A pass proves the bundle is internally consistent and that published customer
identifiers are pseudonymised.

### Reproducibility

Two runs with identical configuration produce identical statistics and **different**
artifact checksums. Compare statistics, not manifests:

```bash
for d in /tmp/cip_a /tmp/cip_b; do
  PYTHONPATH=src uv run python scripts/run_pipeline.py \
    --data-source synthetic --output-dir "$d" >/dev/null
done
uv run python -c "
import json
def stats(p):
    e = json.load(open(f'{p}/evaluation.json'))
    return (e['chosen_k'], e['churn']['candidate']['roc_auc'],
            e['churn']['roc_auc_interval']['lower'],
            e['churn']['locked_policy']['threshold'],
            e['recommendation']['candidate']['ndcg'])
a, b = stats('/tmp/cip_a'), stats('/tmp/cip_b')
print('DETERMINISTIC' if a == b else f'DIFFERS: {a} vs {b}')
"
```

Three things vary between runs, none of them a reported result: wall-clock
`latency_ms`, DuckDB's parallel floating-point `sum()` (measured at up to 1.8e-12 on
about 87 of 333 customers, which then moves borderline K-Means assignments), and
Python set iteration order. Measurements and the pinning workaround are in
[docs/explanation-artifact-contract.md](docs/explanation-artifact-contract.md#what-actually-varies-between-two-identical-runs).

Also note that `--output-dir` is part of the configuration and therefore part of
`run_id`, so the two runs above carry different run ids by design.

## Quality gates

CI (`.github/workflows/ci.yml`) runs the same sequence on every push and pull
request. Status below is measured on the reference machine, Python 3.14 built from
`uv.lock`.

| Gate | Command | Status |
|---|---|---|
| Lint | `uv run ruff check .` | **pass** (`All checks passed!`) |
| Format | `uv run ruff format --check .` | **pass** (68 files) |
| Types | `uv run mypy src app scripts` | **fail**, two config causes, see below |
| Tests | `PYTHONPATH=src uv run pytest --cov=cip` | **pass** (19 passed, ~4m45s) |
| Notebook contract | `PYTHONPATH=src uv run python scripts/validate_notebooks.py` | **pass** (`Validated 7 notebook contracts`) |
| Offline core check | `PYTHONPATH=src uv run python scripts/verify_core.py` | **fail** (`KeyError: 'is_return'`) |

`ruff format` covers Python blocks inside Markdown, so `docs/` is in scope. Run
`uv run ruff format docs/` after editing documentation.

The `mypy` failure has two independent causes, both configuration rather than source
code:

1. `[tool.mypy] python_version = "3.11"` against `numpy` 2.5.1 stubs that use 3.12+ `type` statements: `Type statement is only supported in Python 3.12 and greater`.
2. Raising the version reveals the next one: `scripts/run_pipeline.py: Source file found twice under different module names: "run_pipeline" and "scripts.run_pipeline"`, because `src/cip/cli.py` imports `scripts.run_pipeline`. Needs `--explicit-package-bases` or a `scripts/__init__.py`.

## Canonical transaction dictionary

| Field | Meaning |
|---|---|
| `invoice` | Transaction identifier; `C` prefix is treated as cancellation evidence |
| `stock_code`, `description` | Product identifier and display name |
| `quantity` | Signed units; negative means return/cancellation |
| `invoice_date` | Transaction timestamp |
| `price` | Positive unit price in source currency (GBP for UCI) |
| `customer_id` | Source identifier; published customer artifacts are pseudonymised |
| `is_return` | True for negative quantity or cancellation invoice |
| `gross_revenue` | Positive-purchase revenue before returns |
| `net_revenue` | Signed quantity × unit price |

Missing customer IDs, invalid timestamps, non-positive prices, zero quantities and exact duplicates are excluded and counted. Returns are retained rather than silently discarded. Unmatched returns remain visible as signed transactions; this project does not claim invoice-level return reconciliation.

## Evaluation design

Churn features are constructed strictly before each snapshot. A model is fitted on the earliest labelled snapshot, Platt calibration and the contact policy are locked on the later validation snapshot, and performance is measured once on a later test snapshot. Intervals resample final-test customers. Baselines are prevalence and recency-only models.

Recommendation evaluation removes each eligible customer’s last basket, trains only on their earlier interactions, and compares the item-similarity candidate with popularity on identical users. Reported ranking metrics include Recall@K, NDCG@K, MAP@K, coverage, popularity tendency and latency. Sparse and unseen customers receive a labelled popularity fallback.

Segmentation has no ground truth. Candidate `k` values are assessed using silhouette, the gap statistic with simulation uncertainty and one-SE selection, seed stability, minimum cluster size, and profile interpretability. Cluster IDs remain neutral; optional display labels state their rule.

Retention is period retention. The complete cohort-age grid distinguishes observed zero activity from unavailable follow-up. “Cumulative customer revenue” is historical net revenue and is not called lifetime value.

## Requirements coverage

Each of the 30 functional requirements in
[`specs/001-industrial-statistical-hardening/spec.md`](specs/001-industrial-statistical-hardening/spec.md),
mapped to the code, test, or artifact that satisfies it. Status was verified by
running the code on 2026-08-12, not by inspection alone.

**20 met, 5 partial, 5 not met.**

| FR | Requirement | Status | Evidence |
|---|---|---|---|
| 001 | Explicit data source required | met | `argparse` `choices`; `load_transactions` `else: raise`; `test_explicit_source_is_required_and_never_falls_back` |
| 002 | Validate format and schema first | met | `validate_raw_schema`, `DataContractError`; `test_schema_errors_are_actionable` |
| 003 | Official workbook or documented checksum-verified conversion | partial | `.xlsx`/`.xls`/`.csv` accepted; `input_sha256` is **recorded, never checked** against an expected value, so a conversion is traceable but not verified |
| 004 | Full provenance manifest | met | `build_manifest`; all 17 fields present, confirmed field by field on the real run |
| 005 | Cancellations, returns, duplicates, missing IDs, prices, dates reported separately | met | `CleaningAudit`, 9 counts; real run shows 243,007 / 26,478 / 6,207 / 18,390 |
| 006 | Simulated visibly distinct; headline claims from real data only | met | `is_simulation` in manifest and evaluation; dashboard banner; `test_pipeline_writes_traceable_versioned_artifacts` |
| 007 | Features strictly before labels, 90-day default | met | `make_churn_dataset` (`< cutoff` / `[cutoff, cutoff+90)`); `test_temporal_snapshots_and_feature_label_boundaries` |
| 008 | Fitting, calibration, threshold, testing in non-conflicting roles | met | `_churn_evaluation`; `threshold_selected_on`, `final_test_used_for_selection` |
| 009 | Recency-only plus no-skill baseline | met | `baselines.recency_only` (0.7668) and `baselines.prevalence` (0.5000) |
| 010 | Discrimination, calibration, decision, sample size, effect size, uncertainty | met | `binary_metrics` returns 9 fields including `calibration_curve`; populations and intervals in `evaluation.json` |
| 011 | Thresholds selected without final-test labels | met | `threshold_sweep` runs on validation only; `test_calibration_and_threshold_use_separate_inputs` |
| 012 | Cost default **derived** from offer cost and expected retained gross margin | **not met** | `offer_cost=1.0`, `missed_opportunity_cost=5.0` are asserted constants. No margin term exists anywhere in `src/`. This is the 5:1 ratio clarification C4 replaced. The "heuristic" framing is present (`heuristic_cost`, policy `warning`) |
| 013 | Propensity is not intervention uplift | met | `_policy_metrics` warning on every locked policy; model card prohibited use |
| 014 | Leave-last-basket-out temporal holdout | met | `temporal_last_basket_split`; `test_temporal_last_basket_never_appears_in_training` |
| 015 | Random, popularity **and** co-occurrence baselines | **not met** | Only `popularity_recommend` exists. No random and no co-occurrence baseline in `src/`, `tests/` or `app/` |
| 016 | K=10, coverage, popularity bias, cold start, latency, effect size, uncertainty | met | `recommendation_k=10`; `catalogue_coverage`, `mean_recommended_popularity`, `cold_start_policy`, `latency_ms`, `paired_effects` |
| 017 | Documented valid interpretation per scoring metric | met | `fit_item_neighbors` raises for anything but cosine; scores documented as bounded similarities |
| 018 | Complete cohort-age grid, zeros distinct from censored | met | `cohort_retention.sql` `CASE` nulls unobserved cells; `is_observed`; `test_cohort_grid_distinguishes_zero_from_censored` |
| 019 | Retention measure defined, comparable follow-up | met | `retention_definition` in `evaluation.json`; `is_observed` enables the restriction, which is left to the reader |
| 020 | Selection combines fit, gap, stability, size, interpretability | met | `segment_selection.parquet` carries all five per candidate k |
| 021 | Neutral labels unless rules met **and** mean ARI ≥ 0.75 over ≥100 resamples | **not met** | Pipeline passes `stability_repeats=8`, not 100. `segment_profile` fills `display_label` unconditionally; the 0.80 stability gate in `recommend_k` governs k selection, not labelling |
| 022 | Cumulative revenue not called lifetime value | met | `cumulative_customer_revenue`, `revenue_definition`; `test_cumulative_net_revenue_has_honest_name_and_return_effect` |
| 023 | Dashboard reads versioned artifacts, never refits | met | `load_bundle` is the only read path; `test_dashboard_never_fits_models_or_loads_raw_transactions` |
| 024 | Dashboard exposes run identity, uncertainty, limitations | partial | Banner, `run_id` caption, ROC-AUC interval and non-causal warning all render. Two sections do not, because of column-name mismatches (see [Known gaps](#known-gaps)) |
| 025 | Production logic in tested modules; notebooks import them | met | `validate_notebooks.py` rejects any notebook redefining `make_churn_dataset`, `evaluate_recommender` or `KMeans`, and requires `from cip` |
| 026 | Every notebook executes top-to-bottom from a clean kernel | **not met** | All seven notebooks have 0 of 2 code cells with stored outputs, and `validate_notebooks.py` parses JSON rather than executing. Nothing in the repo or CI runs them |
| 027 | Isolated, locked, one-command setup and validation | partial | `make setup` / `make test` / `make check` exist and `uv.lock` is honoured exactly. But the `mypy` step fails, `verify_core.py` fails, and the interpreter fetch fails behind a proxy |
| 028 | Detect imports from a different checkout | **not met** | No such test exists. There is no `tests/test_environment.py` |
| 029 | Tests cover invalid schemas, temporal boundaries, one-class targets, empty datasets, missing artifacts, determinism, metric preconditions | partial | Covered: invalid schemas, temporal boundaries, generator determinism. Not covered: one-class targets, empty datasets, missing or corrupt artifacts, pipeline-level determinism, the bootstrap `Insufficient valid customer bootstrap samples` guard |
| 030 | Every headline claim links to its evidence artifact | partial | `docs/claims.json` maps 4 claims to JSON-pointer artifact paths. The recommender claims are computed at K=5 while the pointer resolves to a K=10 default run, so that pointer does not reproduce the quoted number without a `recommendation_k=5` override |

### Success criteria

**5 met, 4 partial, 3 not met.**

| SC | Criterion | Status | Evidence |
|---|---|---|---|
| 001 | Clean checkout completes setup, tests, smoke run, notebook validation; imports only itself | partial | Setup, tests, smoke run and notebook validation all pass. `make check` does not, and the import-origin assertion (FR-028) does not exist |
| 002 | 100% of runs produce a manifest with every FR-004 field | met | Verified on 6 runs, synthetic and real |
| 003 | 100% of synthetic outputs labelled simulated | met | `is_simulation` written to two artifacts; dashboard renders `st.error` |
| 004 | Leakage tests prove feature/label separation and threshold isolation | met | Three tests: snapshot boundaries, horizon censoring rejection, calibration/threshold separation |
| 005 | Churn report complete on an untouched real temporal test with the 90-day label | met | Test snapshot 2011-09-10, n=5,179, all FR-009/FR-010 fields present |
| 006 | Recommendation report complete at K=10 on a real leave-last-basket-out population | partial | K=10 reported over 4,255 eligible customers, but the FR-015 baseline set is incomplete |
| 007 | Every interval names its resampling unit; every comparison states estimand and effect size | met | `sampling_unit` on all three estimators (`customer`, `eligible_customer`); `estimand` in the churn block |
| 008 | Stability over ≥100 resamples; rule labels only when mean ARI ≥ 0.75 | **not met** | 8 resamples in the pipeline; labels are not gated on stability |
| 009 | 100% of headline claims linked to reproducible evidence, no placeholders | partial | Churn claims reproduce to 4 decimal places. Recommender claims reproduce only at K=5, which is not the default |
| 010 | All seven notebooks execute from clean kernels with full narrative | **not met** | Never executed; no stored outputs; only 2 code cells each |
| 011 | Cached dashboard pages under 3s; a recommendation under 1s | partial | Recommendation scoring is 4.4 ms median and 5.0 ms p95, far inside 1s. The dashboard's HTML shell serves in under 30 ms, but Streamlit renders over a websocket, so full page-render time was not measured |
| 012 | No known P0 audit issue open at release review | **not met** | See [Known gaps](#known-gaps); the pseudonymisation leak and the two dashboard mismatches are open |

## Known gaps

Verified defects, kept visible rather than described as working. None is fixed by
documentation alone.

| Gap | Effect | Requirement touched |
|---|---|---|
| `cumulative_customer_revenue.parquet` is written at `pipeline.py:200`, before pseudonymisation at line 227 | Source customer IDs are published even when `pseudonymise_ids` is `True`. On a real run those are real identifiers | Privacy assumption; constitution "Data, Safety" |
| `app/dashboard.py:97` reads a `decision` column; the pipeline writes `prioritised` | The flagged-customer count never renders | FR-024 |
| `app/dashboard.py:61` requires `retention_rate`; the artifact provides `period_retention_rate` | The cohort heatmap never renders; the raw grid is shown | FR-018, FR-024 |
| The dashboard caption cites a label gate of "mean ARI ≥ 0.75" | `recommend_k` uses 0.80 and applies it to k selection; labels are never gated | FR-021 |
| `artifact_inventory` hashes every file in the output directory | Stale files from an older schema, and `.gitkeep`, are inventoried into the manifest and then "verified". The real run above reported `artifacts=12` for this reason | FR-004, FR-023 |
| Published recommender claims are at K=5; the default and FR-016 say K=10 | `docs/claims.json` and `docs/business_recommendations.md` quote numbers a default run does not produce | FR-016, FR-030, SC-009 |
| Cost assumptions are asserted at 1.0 and 5.0 | Clarification C4 replaced the 5:1 ratio with a margin-derived cost that was never implemented | FR-012 |
| `scripts/verify_core.py` raises `KeyError: 'is_return'` | Its inline `clean()` stub does not build `is_return`, which `make_churn_dataset` needs | FR-027 |
| `mypy src app scripts` fails on two config issues | `make check` and CI cannot pass | FR-027, SC-001 |
| Notebooks are never executed and have no stored outputs | The research narrative is unverified | FR-026, SC-010 |
| No import-origin test | Nothing detects a second checkout on `sys.path` | FR-028 |
| `cip.__version__` is `0.1.0`; `pyproject.toml` says `1.0.0` | Two answers to "what version produced this?". `manifest.code_version` is the reliable one | |
| `customer_features.parquet` had 5,878 rows against a `customer_count` of 5,939 | The SQL feature layer filters to purchase rows, so 61 return-only customers are absent | |
| `.python-version` pins 3.11 and comments warn that 3.12+ resolves a deadlocking scipy | `uv.lock` pins scipy 1.18.0 at every supported version, and it imports cleanly on 3.14 with 19/19 tests passing. The warning is stale | |

## Privacy, ethics and limitations

- Customer identifiers are pseudonymised in published artifacts, but hashes are not anonymisation against a determined attacker with the source IDs. One artifact currently escapes this; see [Known gaps](#known-gaps).
- Churn estimates are propensity, not treatment effects. A retention action requires randomized intervention evidence before claiming incremental impact.
- The policy’s offer/miss costs and contact capacity are scenario assumptions, not measured economics.
- Online Retail II represents one UK non-store retailer from 2009–2011; external validity and contemporary drift are unknown.
- Returns are retained but not fully reconciled to originating order lines.
- Calibration and ranking quality can drift; feature PSI and outcome monitoring are provided as deployment building blocks.
- Synthetic data is for tests and demonstrations only and never supports real-customer claims.
