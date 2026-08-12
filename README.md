# Customer Intelligence Platform

An evidence-first customer analytics case study built from the UCI Online Retail II transactions. It demonstrates censoring-aware retention, stability-checked behavioural clustering, temporally evaluated and calibrated churn risk, and next-basket recommendations evaluated against a popularity baseline.

The project deliberately reports negative results. On the locked real-data test period, the full churn model is useful but does **not** show a clear AUC improvement over recency alone. The recommender does beat popularity on the same eligible customers. Neither result is causal evidence.

## Verified real-data results

| Analysis | Locked result | Uncertainty / comparison |
|---|---:|---|
| Churn ROC-AUC | 0.771 | Customer bootstrap 95% CI 0.758–0.783 |
| Churn PR-AUC | 0.780 | Test prevalence 0.569 |
| Churn Brier score | 0.195 | ECE (10 bins) 0.072 |
| Full model vs recency-only AUC | +0.0045 | 95% CI −0.0040 to +0.0140; inconclusive |
| Recommender NDCG@5 | 0.120 | Popularity 0.075 |
| Recommender paired NDCG@5 lift | +0.0449 | Customer bootstrap 95% CI 0.0388–0.0514 |
| Selected clusters | 3 | Gap one-SE rule, stability and minimum-size evidence |

These values come from run `c406cbf65eb53179` over 797,815 cleaned lines and 5,939 identified customers. See `docs/claims.json` for machine-readable traceability.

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

## Reproducible quickstart

Prerequisites: Python 3.11–3.14 and [`uv`](https://docs.astral.sh/uv/).

```bash
uv sync --locked --all-extras
PYTHONPATH=src uv run pytest
PYTHONPATH=src uv run python scripts/run_pipeline.py \
  --data-source synthetic --output-dir data/processed
PYTHONPATH=src uv run streamlit run app/dashboard.py
```

No command silently switches sources. Synthetic outputs carry `is_simulation=true` in both the manifest and evaluation artifact.

## Official Online Retail II data

Download the official `online_retail_II.xlsx` from the [UCI dataset page](https://archive.ics.uci.edu/dataset/502/online%2Bretail%2Bii). The dataset contains two workbook sheets spanning 1 December 2009 to 9 December 2011 and is licensed CC BY 4.0.

Verified 2026-08-02:

- UCI archive SHA-256: `572e36277c2390fbfde10664750731e0a86f55e33470d91919085f0408e67bfb`
- Workbook SHA-256: `bcbe73b35f5b7babf197fb0cb983a11f5d9ff929078d4aa53d171b1f2df2e980`
- Citation: Chen, D. (2012), *Online Retail II*, UCI Machine Learning Repository, DOI `10.24432/C5CG6D`.

Run it explicitly:

```bash
PYTHONPATH=src uv run python scripts/run_pipeline.py \
  --data-source uci \
  --input-path data/raw/online_retail_II.xlsx \
  --output-dir data/processed
```

Raw files and generated artifacts are gitignored. The run manifest records the source hash, row counts, dates, exclusions, configuration, seed, code version and every artifact checksum.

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

## Privacy, ethics and limitations

- Customer identifiers are pseudonymised in published artifacts, but hashes are not anonymisation against a determined attacker with the source IDs.
- Churn estimates are propensity, not treatment effects. A retention action requires randomized intervention evidence before claiming incremental impact.
- The policy’s offer/miss costs and contact capacity are scenario assumptions, not measured economics.
- Online Retail II represents one UK non-store retailer from 2009–2011; external validity and contemporary drift are unknown.
- Returns are retained but not fully reconciled to originating order lines.
- Calibration and ranking quality can drift; feature PSI and outcome monitoring are provided as deployment building blocks.
- Synthetic data is for tests and demonstrations only and never supports real-customer claims.

## Quality gates

```bash
uv run ruff check .
uv run ruff format --check .
uv run mypy src app scripts
PYTHONPATH=src uv run pytest --cov=cip
PYTHONPATH=src uv run python scripts/validate_notebooks.py
```

CI executes the same locked gates (`.github/workflows/ci.yml`). The audit mapping
from requirements to evidence is in
[`specs/001-industrial-statistical-hardening/`](specs/001-industrial-statistical-hardening/):
`spec.md` for the requirements, `tasks.md` for their delivery, and
`checklists/quality.md` for the checks.

Two runs with identical configuration produce identical statistics but not
byte-identical artifacts. Three things vary, none of them a reported result:
wall-clock `latency_ms`, DuckDB's parallel floating-point sums, and Python's set
iteration order. See
[docs/explanation-artifact-contract.md](docs/explanation-artifact-contract.md#what-actually-varies-between-two-identical-runs)
for measurements and the correct reproducibility check.
