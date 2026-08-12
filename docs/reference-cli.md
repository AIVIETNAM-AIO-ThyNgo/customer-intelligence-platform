# Reference: command line and run configuration

The pipeline has one entry point, `scripts/run_pipeline.py`, also installed as the
`cip-pipeline` console script. It reads one explicitly named data source, writes a
bundle of versioned artifacts to a directory, and prints the run identity as JSON.

The command never guesses a data source and never falls back from one source to
another. Every value that can change an output is captured in
[`RunConfig`](#runconfig) and copied into `manifest.json` under `configuration`.

## Synopsis

```
run_pipeline.py --data-source {synthetic,uci}
                [--input-path PATH]
                [--output-dir PATH]
                [--seed INT]
                [--synthetic-customers INT]
                [--bootstrap-samples INT]
                [--contact-capacity-fraction FLOAT]
                [--recommendation-mode {replenishment,discovery}]
```

Run it either way:

```bash
PYTHONPATH=src uv run python scripts/run_pipeline.py --data-source synthetic
uv run cip-pipeline --data-source synthetic          # installed console script
```

## Options

| Flag | Type | Default | Effect |
|---|---|---|---|
| `--data-source` | `synthetic` \| `uci` | none, **required** | Selects the source. `synthetic` calls `generate_transactions`; `uci` reads the Online Retail II workbook at `--input-path`. Any other value is rejected by `argparse`. |
| `--input-path` | path | `None` | Path to the UCI workbook (`.xlsx`, `.xls`, or a documented `.csv` conversion). Required when `--data-source uci`; must be omitted for `synthetic` (the loader raises `ValueError` if you pass both). |
| `--output-dir` | path | `data/processed` | Destination for the 11 artifact files. Created if missing. Existing files of the same name are overwritten. |
| `--seed` | int | `42` | Seeds the synthetic generator, the churn model, K-Means, the gap reference simulations, and every bootstrap. |
| `--synthetic-customers` | int | `2000` | Number of simulated customers. Must be at least 50. Ignored when `--data-source uci`. |
| `--bootstrap-samples` | int | `500` | Resamples per interval. Applies to the churn ROC-AUC interval, the paired recency comparison, and all three paired ranking effects. |
| `--contact-capacity-fraction` | float | `0.20` | Share of the scored population the retention policy may contact. Must be in `(0, 1]`. Constrains threshold selection; see [How to tune the contact policy](howto-tune-the-contact-policy.md). |
| `--recommendation-mode` | `replenishment` \| `discovery` | `replenishment` | `replenishment` may re-recommend items the customer already bought. `discovery` masks owned items with `-inf` before ranking. |

Six `RunConfig` fields have no flag: `horizon_days`, `snapshot_spacing_days`,
`recommendation_k`, `offer_cost`, `missed_opportunity_cost`, and
`pseudonymise_ids`. To change those, call `cip.pipeline.run` with a `RunConfig`
instead of using the CLI. See [reference-python-api.md](reference-python-api.md#cippipeline).

## Output

On success the command prints two fields and exits 0:

```json
{
  "run_id": "a9587966ed92e3ec",
  "output_dir": "data/processed"
}
```

`run_id` is the first 16 hex characters of a SHA-256 over the serialized
configuration plus the input file hash. It identifies the *inputs* of a run, not
its outputs, and it does not include the code version. Two runs that differ only
in code produce the same `run_id`. Two runs that differ only in `--output-dir`
produce different `run_id` values, because `output_dir` is part of the
configuration. See [explanation-artifact-contract.md](explanation-artifact-contract.md#run-identity-is-a-hash-of-inputs-not-outputs).

Progress goes to stderr through the `cip.pipeline` logger at `INFO`:

```
2026-08-12 13:34:13,700 INFO cip.pipeline starting evidence pipeline source=synthetic output=data/processed
2026-08-12 13:34:19,155 INFO cip.pipeline completed evidence pipeline run_id=a9587966ed92e3ec artifacts=10
```

The `artifacts=10` count is the inventory size, which excludes `manifest.json`
itself. The directory holds 11 files. Every artifact is listed in
[reference-artifacts.md](reference-artifacts.md).

## Exit behaviour and errors

The command has no error handling of its own: a failed validation raises and
Python exits non-zero with a traceback. The messages you are most likely to see:

| Message | Raised by | Cause |
|---|---|---|
| `--input-path is required when --data-source=uci` | `RunConfig.validate` | UCI source selected with no workbook path. |
| `path must not be provided for the synthetic source` | `load_transactions` | `--input-path` passed together with `--data-source synthetic`. |
| `UCI source not found: <path>` | `_read_uci` | The workbook path does not exist. |
| `UCI input must be an .xlsx, .xls or documented .csv conversion` | `_read_uci` | Unsupported file suffix. |
| `contact_capacity_fraction must be in (0, 1]` | `RunConfig.validate` | Value `<= 0` or `> 1`. |
| `synthetic_customers must be at least 50` | `RunConfig.validate` | Too few customers to build three temporal snapshots. |
| `snapshot spacing must be at least the label horizon` | `RunConfig.validate` | `snapshot_spacing_days < horizon_days`. |
| `At least 180 feature days plus three temporal label windows are required` | `choose_temporal_snapshots` | The source history is too short to place train, validation, and test snapshots. |
| `Missing required transaction columns: ...` | `validate_raw_schema` | The source lacks one of the eight raw columns. |
| `No valid transaction rows remain after cleaning` | `clean_transactions` | Every row was excluded. |
| `Churn training target must contain both classes` | `train_churn_model` | The training snapshot produced only churners or only non-churners. |

## RunConfig

`cip.config.RunConfig` is a frozen dataclass. Instances are immutable; build a new
one to change a value. All 14 fields:

| Field | Type | Default | Notes |
|---|---|---|---|
| `data_source` | `Literal["synthetic", "uci"]` | `"synthetic"` | The CLI always sets this explicitly. |
| `input_path` | `Path \| None` | `None` | Required for `uci`. |
| `output_dir` | `Path` | `PROCESSED_DIR` | Part of `run_id`, so changing it changes run identity. |
| `seed` | `int` | `42` | Single seed threaded through every stochastic step. |
| `synthetic_customers` | `int` | `2000` | Minimum 50. |
| `horizon_days` | `int` | `90` | Label window length. The churn target is "no purchase in the next `horizon_days`". |
| `snapshot_spacing_days` | `int` | `120` | Gap between the train, validation, and test snapshots. Must be `>= horizon_days`. |
| `recommendation_k` | `int` | `10` | Ranking cutoff for reported recommender metrics. |
| `recommendation_mode` | `Literal["replenishment", "discovery"]` | `"replenishment"` | |
| `offer_cost` | `float` | `1.0` | Assumed cost of contacting a customer who would not have churned (false positive). |
| `missed_opportunity_cost` | `float` | `5.0` | Assumed cost of failing to contact a churner (false negative). |
| `contact_capacity_fraction` | `float` | `0.20` | Must be in `(0, 1]`. |
| `pseudonymise_ids` | `bool` | `True` | When true, published customer IDs become `cust_<12 hex>`. |
| `bootstrap_samples` | `int` | `500` | |

`offer_cost` and `missed_opportunity_cost` are scenario assumptions, not measured
economics. They set the shape of the cost curve used to pick a threshold and
nothing else.

### Methods

**`validate() -> RunConfig`** raises `ValueError` on any invalid combination and
otherwise returns `self`. `cip.pipeline.run` calls it for you.

**`to_dict() -> dict`** returns every field with `input_path` and `output_dir`
converted to strings, ready for the manifest.

### Module constants

`cip.config` also exports paths resolved relative to the installed package:

| Name | Value |
|---|---|
| `PROJECT_ROOT` | Two parents above `cip/config.py`, that is the repository root. |
| `DATA_DIR` | `PROJECT_ROOT / "data"` |
| `RAW_DIR` | `DATA_DIR / "raw"` |
| `PROCESSED_DIR` | `DATA_DIR / "processed"` |
| `SQL_DIR` | `PROJECT_ROOT / "sql"` |
| `RANDOM_SEED` | `42` |

`PROCESSED_DIR` is the only directory the Streamlit dashboard reads. The dashboard
has no path option, so if you write a run somewhere else you have to point the
dashboard at it by other means. See
[tutorial-first-run.md](tutorial-first-run.md#step-4-open-the-dashboard).

## Make targets

`Makefile` wraps the common commands. Each one is a thin alias:

| Target | Command |
|---|---|
| `make setup` | `uv python install 3.11` then `uv sync --locked --all-extras` |
| `make test` | `PYTHONPATH=src uv run pytest --cov=cip --cov-report=term-missing` |
| `make check` | `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src app scripts` |
| `make pipeline` | `PYTHONPATH=src uv run python scripts/run_pipeline.py --data-source synthetic` |
| `make dashboard` | `PYTHONPATH=src uv run streamlit run app/dashboard.py` |

`make pipeline` writes to the default `data/processed`, which is what the
dashboard reads.

## Helper scripts

| Script | Purpose |
|---|---|
| `scripts/run_pipeline.py` | The pipeline entry point documented above. |
| `scripts/build_notebooks.py` | Regenerates the seven research notebooks from a declarative spec in the script. Overwrites `notebooks/*.ipynb`. |
| `scripts/validate_notebooks.py` | Checks the research/production contract: all seven notebooks exist, each imports `cip`, none redefines `make_churn_dataset`, `evaluate_recommender`, or `KMeans`, and each contains the sections Question, Estimand, limitations, conclusion. Prints `Validated 7 notebook contracts`. Exits non-zero on the first violation. |
| `scripts/verify_core.py` | Offline check of the model and statistics core with pandas standing in for the DuckDB layer. Useful when `duckdb`, `pyarrow`, `streamlit`, or `pytest` are unavailable. |

Despite its name, `validate_notebooks.py` does not execute notebooks. It parses
their JSON and checks for required tokens. Nothing in the repository currently
runs the notebooks top to bottom.

## Related

- [Tutorial: your first run](tutorial-first-run.md) walks through setup, a run, and the dashboard.
- [How to run on the real UCI data](howto-run-on-real-uci-data.md) covers the download, checksum, and the flags for a real-data run.
- [Reference: Python API](reference-python-api.md) documents `cip.pipeline.run` and every analysis module.
- [Reference: artifacts](reference-artifacts.md) documents each output file and column.
