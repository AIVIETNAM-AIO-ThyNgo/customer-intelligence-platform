# Quickstart: Customer Intelligence Platform (clean-room)

**Branch**: `001-industrial-statistical-hardening` | **Date**: 2026-08-03

This is the clean-room validation path referenced by SC-001. It assumes a fresh
checkout, no other editable install of `cip` on the machine, and Python 3.11.
Every command is offline except the optional real-data download in Step 4.

## 0. Prerequisites

- `uv` (https://docs.astral.sh/uv/) — the environment manager. Install once:
  `curl -LsSf https://astral.sh/uv/install.sh | sh`.
- `git`, `make`, and a POSIX shell (macOS/Linux; the reference machine is arm64/16 GB).
- Python 3.11 is pinned in `.python-version`; `make setup` fetches it via uv, so it
  need not be preinstalled. **Do not use 3.12+**: that resolves scipy 1.18, whose FFT
  extension deadlocks on import.
- No network needed for the synthetic path once the env is built.

## 1. Isolated, locked environment (one command)

```bash
make setup        # uv installs Python 3.11 and syncs the exact deps from uv.lock into .venv
```

This builds the environment from `uv.lock` (not a fresh resolve), so versions match
those used for evaluation (FR-027, CHK009). Do **not** `pip install cip` globally —
the isolation test in Step 3 fails if a different checkout is importable (FR-028).

## 2. Quality gate (tests, lint, types)

```bash
make test         # PYTHONPATH=src uv run pytest --cov=cip --cov-report=term-missing
make check        # ruff check + ruff format --check + mypy src app scripts
```

Expected: 19 tests pass; coverage prints; ruff and mypy report no errors.

Two gaps to know about. FR-028 calls for an import-origin assertion proving `cip`
resolves to *this* checkout rather than another installed copy; no such test exists
(there is no `tests/test_environment.py`). And `tests/test_dashboard_import.py`
parses `app/dashboard.py` with `ast` rather than importing it, so a passing suite
does not prove the dashboard starts. Check that by hand in Step 6.

## 3. Synthetic smoke run (simulation only — never a headline claim)

```bash
make pipeline     # == python scripts/run_pipeline.py --data-source synthetic
```

Writes eleven files to `data/processed/`: `manifest.json`, `evaluation.json`,
`customer_features.parquet`, `cohort_retention.parquet`,
`cumulative_customer_revenue.parquet`, `segment_profile.parquet`,
`segment_selection.parquet`, `recommendations.parquet`,
`recommendation_user_metrics.parquet`, `churn_model.joblib`, and
`segment_model.joblib`. In the manifest, `is_simulation = true` — these numbers are
smoke-test output and must be labelled as simulation everywhere they appear
(C1, FR-006). Every file is documented in
[`docs/reference-artifacts.md`](../../docs/reference-artifacts.md).

Determinism check (SC-004 support): compare the reported statistics, **not** the
manifests. Two runs with identical configuration produce identical statistics and
different artifact checksums. A byte-comparison of manifests always reports a
difference, for three reasons that are not results: wall-clock `latency_ms` in
`evaluation.json`, DuckDB's parallel floating-point `sum()` (about 87 of 333
customers differing by up to 1.8e-12 in `monetary`, which then moves borderline
K-Means assignments), and Python set iteration order in
`mean_recommended_popularity`. Measurements and the fix are in
[`docs/explanation-artifact-contract.md`](../../docs/explanation-artifact-contract.md#what-actually-varies-between-two-identical-runs).

```bash
PYTHONPATH=src uv run python scripts/run_pipeline.py --data-source synthetic --output-dir /tmp/cip_a
PYTHONPATH=src uv run python scripts/run_pipeline.py --data-source synthetic --output-dir /tmp/cip_b
uv run python -c "
import json
def stats(p):
    e = json.load(open(f'{p}/evaluation.json'))
    return (e['chosen_k'], e['churn']['candidate']['roc_auc'],
            e['churn']['roc_auc_interval']['lower'], e['churn']['locked_policy']['threshold'],
            e['recommendation']['candidate']['ndcg'])
a, b = stats('/tmp/cip_a'), stats('/tmp/cip_b')
print('DETERMINISTIC' if a == b else f'DIFFERS: {a} vs {b}')
"
```

Note that `--output-dir` is part of the configuration and therefore part of
`run_id`, so these two runs have different run ids by design.

## 4. Real data (required for headline claims — Clarification C1)

Headline/business results MUST come from the real dataset. Download the official
UCI **Online Retail II** workbook (dataset 502, ~43.5 MB `.xlsx`, CC BY 4.0):

```bash
mkdir -p data/raw
# Download online_retail_II.xlsx from
#   https://archive.ics.uci.edu/dataset/502/online+retail+ii
# into data/raw/, then record its checksum for the manifest:
shasum -a 256 data/raw/online_retail_II.xlsx
```

Run the real pipeline (explicit source — the loader never auto-detects, FR-001):

```bash
PYTHONPATH=src uv run python scripts/run_pipeline.py \
  --data-source uci \
  --input-path data/raw/online_retail_II.xlsx \
  --output-dir data/processed
```

Confirm the manifest records `data_source="uci"`, `is_simulation=false`, a non-null
`input_sha256`, and a populated `cleaning_audit` (returns/cancellations counted, not
dropped — FR-005). This run is the source of every headline figure and every
`docs/claims.json` entry.

## 5. Research notebooks (clean-kernel execution)

```bash
PYTHONPATH=src uv run python scripts/validate_notebooks.py   # prints "Validated 7 notebook contracts"
```

Each notebook imports `cip` (no duplicated production logic, FR-025/026) and states
question, estimand, method, results, diagnostics, limitations, and conclusion.

Despite the FR-026 requirement that every notebook execute top-to-bottom from a
clean kernel, this script does **not** execute them. It parses the notebook JSON and
checks that each file exists, imports `cip`, does not redefine
`make_churn_dataset`/`evaluate_recommender`/`KMeans`, and contains the required
narrative sections. Clean-kernel execution is currently a manual step.

## 6. Dashboard (reads locked artifacts, never refits)

```bash
make dashboard    # streamlit run app/dashboard.py
```

The dashboard loads the artifact bundle read-only via `artifacts.load_bundle` and
fails safely if artifacts are missing, stale, or schema-incompatible (FR-023/024).
It shows the simulation/real banner, `run_id`, churn threshold + uncertainty + the
non-causal warning, recommendations with names/scores/baseline context/fallback
status, and the cohort and segment tables.

First start takes about 90 seconds while Streamlit loads its dependencies. Wait for
`You can now view your Streamlit app in your browser` before loading the page.

Three renderings do not match this description in the current code, all column-name
mismatches rather than missing analysis. The cohort heatmap is gated on a
`retention_rate` column and the artifact provides `period_retention_rate`, so the
raw grid renders instead. The flagged-customer count is gated on a `decision` column
and the artifact provides `prioritised`, so that line never appears. And the segment
caption cites a label gate of "mean ARI >= 0.75" while `recommend_k` uses 0.80 and
`segment_profile` fills `display_label` unconditionally. See
[`docs/reference-artifacts.md`](../../docs/reference-artifacts.md#known-gaps).

## 7. Release evidence (maintainers)

Before flipping `spec.md` status from Draft:

```bash
make check && make test          # engineering gates (CHK052)
# real + synthetic pipelines twice → identical statistics (CHK012, see Step 3)
# benchmark on the reference machine (CHK055, SC-011)
```

`release-evidence.md` does not exist yet. Until it does, the audit trail is
`spec.md` (requirements), `tasks.md` (delivery), and `checklists/quality.md`.

## Troubleshooting

- **"--input-path is required when --data-source=uci"** — pass the workbook path
  (Step 4); the pipeline refuses to guess.
- **`ArtifactCompatibilityError` in the dashboard** — artifacts are stale or from an
  older schema; re-run the pipeline (Step 3 or 4) to regenerate the bundle.
- **`cip` imports from another location** — a different editable install is on
  `sys.path`; recreate `.venv` (`make setup`) and run via the `PYTHONPATH=src`
  targets so this checkout wins.
