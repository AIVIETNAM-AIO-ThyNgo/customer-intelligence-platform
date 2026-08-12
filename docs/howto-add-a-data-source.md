# How to add a data source

By the end you will have a third source alongside `synthetic` and `uci`, wired into
the CLI, the loader, and the manifest, with a test proving it cannot be selected by
accident.

The design rule to preserve: a source is named explicitly on every run and the
loader never falls back from one to another. That rule is what makes
`manifest.data_source` and `is_simulation` trustworthy.

## Prerequisites

- A working environment (`make setup`).
- Your source can produce the eight raw columns listed in Step 1, or you can map to them.
- Familiarity with [reference-python-api.md](reference-python-api.md#cipdatacontracts) for the contract and cleaning policy.

This guide uses a Parquet export named `warehouse` as the worked example.

## Step 1: Check your columns against the contract

`cip.data.contracts.RAW_COLUMNS` is the required set:

| Column | Meaning |
|---|---|
| `invoice` | Transaction id. A `C` prefix is read as cancellation evidence. |
| `stock_code` | Product id. |
| `description` | Product display name. |
| `quantity` | Signed units. Negative means a return. |
| `invoice_date` | Timestamp. |
| `price` | Positive unit price. |
| `customer_id` | Must be numeric after missing values are dropped. |
| `country` | Free text. |

Two constraints are easy to miss. `customer_id` has to be coercible to `int64`, so a
source using UUIDs or email addresses needs a numeric surrogate key before it
reaches `clean_transactions`. And cancellations are detected only by the `C` prefix
on `invoice`; if your warehouse marks them with a boolean column instead, encode
that into the invoice string or your cancellation count will read zero.

Everything downstream (`is_return`, `gross_revenue`, `net_revenue`, `line_revenue`)
is derived by `clean_transactions`. Do not compute those yourself.

## Step 2: Add a reader

Put the reader in `src/cip/data/loader.py` next to `_read_uci`. It returns a raw
frame and does no cleaning.

```python
def _read_warehouse(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Warehouse export not found: {path}")
    if path.suffix.lower() != ".parquet":
        raise ValueError("Warehouse input must be a .parquet export")
    return pd.read_parquet(path)
```

Raise on anything you cannot read. A reader that returns an empty frame on a bad
path pushes a confusing `DataContractError` downstream instead of naming the real
problem.

If your source names columns differently, extend `_RAW_RENAME` rather than renaming
inside the reader. The mapping is applied once for every source:

```python
_RAW_RENAME = {
    # keep the existing Online Retail I and II entries, then add yours
    "order_id": "invoice",
    "sku": "stock_code",
    "unit_price": "price",
}
```

Mapping keys not present in a given source are ignored, so adding entries is safe
for the existing two sources.

## Step 3: Register it in the loader

Add a branch to `load_transactions`, keeping the shape of the existing ones:

```python
def load_transactions(
    source: str,
    *,
    path: Path | None = None,
    synthetic_customers: int = 2_000,
    seed: int = 42,
) -> tuple[pd.DataFrame, CleaningAudit]:
    if source == "synthetic":
        if path is not None:
            raise ValueError("path must not be provided for the synthetic source")
        raw = generate_transactions(n_customers=synthetic_customers, seed=seed)
    elif source == "uci":
        if path is None:
            raise ValueError("path is required for the UCI source")
        raw = _read_uci(Path(path))
    elif source == "warehouse":
        if path is None:
            raise ValueError("path is required for the warehouse source")
        raw = _read_warehouse(Path(path))
    else:
        raise ValueError(
            f"Unsupported data source {source!r}; choose 'synthetic', 'uci' or 'warehouse'"
        )
    return _clean_transactions(raw.rename(columns=_RAW_RENAME))
```

Keep three things:

- The explicit `path is None` check, so a missing path fails with your message rather than deep inside pandas.
- The `else` that raises. Never default to synthetic.
- The single `_clean_transactions` call at the end, so every source gets the same policy and the same audit.

## Step 4: Widen the type and the CLI

`cip/config.py`:

```python
DataSource = Literal["synthetic", "uci", "warehouse"]
```

Then require a path for it in `RunConfig.validate`:

```python
def validate(self) -> RunConfig:
    if self.data_source in ("uci", "warehouse") and self.input_path is None:
        raise ValueError(f"--input-path is required when --data-source={self.data_source}")
    ...
```

`scripts/run_pipeline.py`:

```python
parser.add_argument("--data-source", required=True, choices=("synthetic", "uci", "warehouse"))
```

`argparse` rejects anything outside `choices` before your code runs, which is the
first of the two guards. `RunConfig.validate` is the second, for callers using the
Python API.

## Step 5: Decide whether it is simulation

Both the manifest and the evaluation set `is_simulation` from a single comparison:

```text
provenance.build_manifest:  "is_simulation": config["data_source"] == "synthetic",
pipeline.run:               "is_simulation": config.data_source == "synthetic",
```

A real warehouse export is not simulation, so both are already correct and you
change nothing. If your source is another generator, add it to both comparisons or
its output will be presented as real. That flag drives the dashboard's red banner,
so getting it wrong is the one mistake here that reaches a slide.

## Step 6: Test that it cannot be selected by accident

Extend `tests/test_data.py`, following
`test_explicit_source_is_required_and_never_falls_back`:

```python
import pytest
from cip.data.loader import load_transactions


def test_warehouse_source_requires_an_explicit_path(tmp_path):
    with pytest.raises(ValueError, match="path is required"):
        load_transactions("warehouse")

    with pytest.raises(FileNotFoundError, match="Warehouse export not found"):
        load_transactions("warehouse", path=tmp_path / "missing.parquet")


def test_unknown_source_never_falls_back_to_synthetic():
    with pytest.raises(ValueError, match="Unsupported data source"):
        load_transactions("warehouse_typo", path=None)


def test_warehouse_export_satisfies_the_contract(tmp_path):
    export = tmp_path / "export.parquet"
    build_fixture_export(export)  # your fixture, using the eight raw columns
    frame, audit = load_transactions("warehouse", path=export)
    assert audit.output_rows > 0
    assert audit.input_rows >= audit.output_rows
    assert not frame.empty
```

The third test is the one that catches contract drift when the warehouse schema
changes under you.

## Verification

```bash
# 1. Quality gates still pass, including the widened Literal type.
make check
make test

# 2. The new source runs end to end.
PYTHONPATH=src uv run python scripts/run_pipeline.py \
  --data-source warehouse --input-path data/raw/export.parquet --output-dir /tmp/cip_wh

# 3. Provenance is recorded correctly.
uv run python -c "
import json
m = json.load(open('/tmp/cip_wh/manifest.json'))
print('data_source  ', m['data_source'])
print('is_simulation', m['is_simulation'])
print('input_sha256 ', m['input_sha256'])
print('rows         ', m['row_count'], 'customers', m['customer_count'])
print('audit        ', m['cleaning_audit'])
assert m['data_source'] == 'warehouse'
assert m['is_simulation'] is False
assert m['input_sha256'] is not None
"

# 4. A bad source name still fails loudly.
PYTHONPATH=src uv run python scripts/run_pipeline.py --data-source wharehouse ; echo "exit=$?"
```

Step 4 should print an `argparse` error listing the valid choices and exit 2.

`make check` matters more than it looks: `mypy` runs over `src app scripts`, so
widening `DataSource` in one place and forgetting the CLI `choices` shows up as a
type error rather than a runtime surprise.

## Troubleshooting

**`Missing required transaction columns: ...`**
Your export lacks a column from `RAW_COLUMNS`. Add it to `_RAW_RENAME` if it exists
under another name, or produce it in the export.

**`customer_id contains non-numeric values after missing-value filtering`**
`clean_transactions` casts to `int64` after dropping nulls. Map your identifiers to
integers upstream. Do not hash them here: `pseudonymise_customer_id` runs later, and
hashing twice makes the artifact IDs unjoinable to your warehouse.

**`No valid transaction rows remain after cleaning`**
Everything was excluded. Print the audit to see which rule did it:

```python
from cip.data.contracts import clean_transactions

frame, audit = clean_transactions(raw)
print(audit.to_dict())
```

The usual causes are prices at or below zero and timestamps that do not parse.

**`At least 180 feature days plus three temporal label windows are required`**
Your export is too short. With the defaults you need roughly 570 days of history.
Widen the export window rather than shrinking `horizon_days`, which changes what
churn means.

**Cancellation count is zero on a source that has returns**
Returns arrive as negative `quantity` (so `is_return` is true) but cancellations are
detected only from the `C` invoice prefix. Encode cancellations into the invoice
string if you need that count separated.

**Every run reports `is_simulation: true`**
`data_source` is still `"synthetic"`. Check the flag you passed; the CLI requires it,
but the Python API defaults `RunConfig.data_source` to `"synthetic"`.

## Related

- [Reference: cip.data.contracts](reference-python-api.md#cipdatacontracts) for the full cleaning policy.
- [Reference: CLI](reference-cli.md) for flags and error messages.
- [Reference: manifest.json](reference-artifacts.md#manifestjson) for the provenance fields your source populates.
- [Why the dashboard reads locked artifacts](explanation-artifact-contract.md) for why provenance is recorded the way it is.
