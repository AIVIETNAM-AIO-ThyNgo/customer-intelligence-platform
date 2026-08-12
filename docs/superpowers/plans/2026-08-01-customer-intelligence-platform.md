# Customer Intelligence Platform Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build an end-to-end Customer Intelligence Platform on one e-commerce transaction dataset that produces cohort/LTV analytics, customer segments, a churn-propensity score with a cost-based decision threshold, a KNN next-best-item recommender, a statistically validated evaluation layer, and a Streamlit dashboard plus a one-page business writeup.

**Architecture:** A single cleaned transaction table is the source of truth. A DuckDB SQL layer derives cohort/retention/LTV tables and per-customer RFM features. Those features feed three independent modeling modules (K-Means segmentation, logistic churn scoring, KNN recommendation), each validated by a shared evaluation module (cross-validation + paired hypothesis test + bootstrap CI). A pipeline runner materializes Parquet artifacts that a Streamlit dashboard reads. Everything runs offline via a synthetic data generator; dropping the real `online_retail_II.csv` into `data/raw/` transparently swaps in real data.

**Tech Stack:** Python 3.11+, pandas, numpy, DuckDB (SQL + window functions), scikit-learn (KMeans, KNN, LogisticRegression), scipy (hypothesis test), pyarrow (Parquet), Streamlit (dashboard), pytest (TDD).

**Teammate ownership (5-person team, ~3 weeks):**
- **Member A — Data + SQL layer:** Tasks 0, 1, 2.
- **Member B — Segmentation:** Task 3.
- **Member C — Scoring:** Task 4.
- **Member D — Action / recommender:** Task 5.
- **Member E — Evaluation:** Task 6.
- **Integration (shared, A+E lead):** Tasks 7, 8.

## Global Constraints

- Python version floor: `requires-python = ">=3.11"`.
- Package import root is `cip` under `src/`; install editable with `pip install -e .` so tests import `cip.*`.
- Determinism: every stochastic call uses `seed = 42` unless a task states otherwise. Constant lives in `cip.config.RANDOM_SEED`.
- Offline-first: no test and no default code path may require network. Real data is used only if `data/raw/online_retail_II.csv` exists.
- Canonical cleaned-transaction columns, in this exact order: `invoice`, `stock_code`, `description`, `quantity`, `invoice_date`, `price`, `customer_id`, `country`, `line_revenue`.
- `line_revenue = quantity * price`.
- Churn convention: label `1` means the customer **will churn** (no purchase in the horizon window); the intervention (retention offer) fires when predicted churn is above threshold.
- All money and rate columns are floats; all count/day columns are ints.

---

### Task 0: Repository scaffold, packaging, and tooling

**Files:**
- Create: `pyproject.toml`
- Create: `requirements.txt`
- Create: `.gitignore`
- Create: `Makefile`
- Create: `src/cip/__init__.py`
- Create: `src/cip/config.py`
- Create: `tests/__init__.py`
- Create: `tests/conftest.py`

**Interfaces:**
- Consumes: nothing (first task).
- Produces: importable package `cip`; `cip.config` exposing `PROJECT_ROOT: Path`, `DATA_DIR`, `RAW_DIR`, `PROCESSED_DIR`, `SQL_DIR`, `RAW_CSV: Path`, `RANDOM_SEED: int = 42`. Pytest fixtures `transactions`, `con`, `features`.

- [ ] **Step 1: Initialize the repo and directory skeleton**

```bash
git init
mkdir -p src/cip/data src/cip/sql_layer src/cip/segmentation src/cip/scoring src/cip/action src/cip/evaluation
mkdir -p sql app docs/superpowers/plans data/raw data/processed tests scripts
```

- [ ] **Step 2: Write `pyproject.toml`**

```toml
[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[project]
name = "customer-intelligence-platform"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = [
    "pandas>=2.0",
    "numpy>=1.26",
    "scikit-learn>=1.4",
    "scipy>=1.11",
    "duckdb>=0.10",
    "pyarrow>=14.0",
    "streamlit>=1.30",
]

[project.optional-dependencies]
dev = ["pytest>=8.0"]

[tool.setuptools.packages.find]
where = ["src"]

[tool.pytest.ini_options]
testpaths = ["tests"]
```

- [ ] **Step 3: Write `requirements.txt`**

```text
pandas>=2.0
numpy>=1.26
scikit-learn>=1.4
scipy>=1.11
duckdb>=0.10
pyarrow>=14.0
streamlit>=1.30
pytest>=8.0
```

- [ ] **Step 4: Write `.gitignore`**

```text
__pycache__/
*.pyc
.pytest_cache/
*.egg-info/
.venv/
data/raw/*
!data/raw/.gitkeep
data/processed/*
!data/processed/.gitkeep
.DS_Store
```

- [ ] **Step 5: Add keep-files so empty data dirs are tracked**

```bash
touch data/raw/.gitkeep data/processed/.gitkeep
```

- [ ] **Step 6: Write `Makefile`**

```makefile
.PHONY: setup test pipeline dashboard
setup:
	python -m pip install -e ".[dev]"
test:
	pytest -q
pipeline:
	python scripts/run_pipeline.py
dashboard:
	streamlit run app/dashboard.py
```

- [ ] **Step 7: Write `src/cip/__init__.py`**

```python
"""Customer Intelligence Platform package."""

__version__ = "0.1.0"
```

- [ ] **Step 8: Write `src/cip/config.py`**

```python
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
SQL_DIR = PROJECT_ROOT / "sql"

RAW_CSV = RAW_DIR / "online_retail_II.csv"
RANDOM_SEED = 42
```

- [ ] **Step 9: Write empty `__init__.py` for every subpackage and `tests/__init__.py`**

```bash
touch src/cip/data/__init__.py src/cip/sql_layer/__init__.py \
      src/cip/segmentation/__init__.py src/cip/scoring/__init__.py \
      src/cip/action/__init__.py src/cip/evaluation/__init__.py \
      tests/__init__.py
```

- [ ] **Step 10: Write `tests/conftest.py`** (fixtures depend on Tasks 1–2 code; they import lazily so collection still works)

```python
import pytest


@pytest.fixture
def transactions():
    from cip.data.generate import generate_transactions
    from cip.data.loader import clean_transactions

    return clean_transactions(generate_transactions(n_customers=300, seed=1))


@pytest.fixture
def con(transactions):
    from cip.data.loader import get_duckdb_connection

    return get_duckdb_connection(transactions)


@pytest.fixture
def features(con):
    from cip.sql_layer.analytics import customer_features

    return customer_features(con)
```

- [ ] **Step 11: Install and verify the package imports**

Run: `python -m pip install -e ".[dev]" && python -c "import cip, cip.config; print(cip.config.RANDOM_SEED)"`
Expected: prints `42` with no import error.

- [ ] **Step 12: Commit**

```bash
git add pyproject.toml requirements.txt .gitignore Makefile src tests data/raw/.gitkeep data/processed/.gitkeep
git commit -m "chore: scaffold package, tooling, and test fixtures"
```

---

### Task 1: Data layer — synthetic generator, cleaner, loader, DuckDB connection

**Files:**
- Create: `src/cip/data/generate.py`
- Create: `src/cip/data/loader.py`
- Test: `tests/test_data.py`

**Interfaces:**
- Consumes: `cip.config` (Task 0).
- Produces:
  - `generate_transactions(n_customers: int = 2000, seed: int = 42) -> pandas.DataFrame` with columns `invoice, stock_code, description, quantity, invoice_date, price, customer_id, country` (`invoice_date` is `datetime64[ns]`).
  - `TRANSACTION_COLUMNS: list[str]` (the 9 canonical cleaned columns).
  - `clean_transactions(df: pandas.DataFrame) -> pandas.DataFrame` returning the 9 canonical columns; drops null `customer_id`, non-positive `quantity`/`price`; adds `line_revenue`.
  - `load_transactions() -> pandas.DataFrame` (reads `RAW_CSV` if present, else synthetic; always cleaned).
  - `get_duckdb_connection(transactions: pandas.DataFrame) -> duckdb.DuckDBPyConnection` with a registered relation named `transactions`.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_data.py
import pandas as pd
from cip.data.generate import generate_transactions
from cip.data.loader import clean_transactions, load_transactions, get_duckdb_connection

RAW_COLS = {
    "invoice",
    "stock_code",
    "description",
    "quantity",
    "invoice_date",
    "price",
    "customer_id",
    "country",
}


def test_generate_schema():
    df = generate_transactions(n_customers=50, seed=1)
    assert RAW_COLS.issubset(set(df.columns))
    assert len(df) > 0
    assert pd.api.types.is_datetime64_any_dtype(df["invoice_date"])


def test_clean_adds_revenue_and_filters():
    raw = generate_transactions(n_customers=50, seed=2)
    clean = clean_transactions(raw)
    assert "line_revenue" in clean.columns
    assert (clean["quantity"] > 0).all()
    assert (clean["price"] > 0).all()
    assert str(clean["customer_id"].dtype).startswith("int")
    assert (clean["line_revenue"] == clean["quantity"] * clean["price"]).all()


def test_load_transactions_offline():
    df = load_transactions()
    assert len(df) > 0 and "line_revenue" in df.columns


def test_duckdb_connection_registers_table():
    df = clean_transactions(generate_transactions(n_customers=30, seed=3))
    con = get_duckdb_connection(df)
    n = con.execute("SELECT count(*) FROM transactions").fetchone()[0]
    assert n == len(df)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_data.py -q`
Expected: FAIL / errors — `cip.data.generate` and `cip.data.loader` do not exist yet.

- [ ] **Step 3: Implement `src/cip/data/generate.py`**

```python
import numpy as np
import pandas as pd

_COUNTRIES = [
    "United Kingdom",
    "France",
    "Germany",
    "Spain",
    "Netherlands",
    "EIRE",
    "Portugal",
    "Belgium",
]
_PRODUCTS = [(f"SKU{1000 + i}", f"Product {i}") for i in range(60)]

_START = pd.Timestamp("2023-01-01")
_END = pd.Timestamp("2024-12-31")


def generate_transactions(n_customers: int = 2000, seed: int = 42) -> pd.DataFrame:
    """Generate synthetic transaction lines resembling the Online Retail II schema.

    ~40% of customers are 'churners' (few, early orders); the rest are active
    with more, later orders. This yields both retention structure and a
    learnable churn signal.
    """
    rng = np.random.default_rng(seed)
    span_days = (_END - _START).days
    rows = []
    invoice_counter = 1
    for cid in range(10000, 10000 + n_customers):
        signup = _START + pd.Timedelta(days=int(rng.integers(0, int(span_days * 0.6))))
        is_churner = rng.random() < 0.4
        n_orders = int(rng.integers(1, 6)) if is_churner else int(rng.integers(3, 20))
        base_gap = int(rng.integers(15, 60))
        country = _COUNTRIES[int(rng.integers(0, len(_COUNTRIES)))]
        order_date = signup
        for _ in range(n_orders):
            if order_date > _END:
                break
            invoice = f"INV{invoice_counter:06d}"
            invoice_counter += 1
            n_lines = int(rng.integers(1, 6))
            picks = rng.choice(len(_PRODUCTS), size=n_lines, replace=False)
            for p in picks:
                sku, desc = _PRODUCTS[int(p)]
                qty = int(rng.integers(1, 12))
                price = round(float(rng.uniform(1.0, 50.0)), 2)
                rows.append((invoice, sku, desc, qty, order_date, price, cid, country))
            gap = max(int(rng.normal(base_gap, base_gap * 0.3)), 3)
            order_date = order_date + pd.Timedelta(days=gap)
    df = pd.DataFrame(
        rows,
        columns=[
            "invoice",
            "stock_code",
            "description",
            "quantity",
            "invoice_date",
            "price",
            "customer_id",
            "country",
        ],
    )
    df["invoice_date"] = pd.to_datetime(df["invoice_date"])
    return df
```

- [ ] **Step 4: Implement `src/cip/data/loader.py`**

```python
import duckdb
import pandas as pd

from cip.config import RAW_CSV
from cip.data.generate import generate_transactions

TRANSACTION_COLUMNS = [
    "invoice",
    "stock_code",
    "description",
    "quantity",
    "invoice_date",
    "price",
    "customer_id",
    "country",
    "line_revenue",
]

# Maps the real Online Retail II headers onto our canonical names.
_RAW_RENAME = {
    "Invoice": "invoice",
    "StockCode": "stock_code",
    "Description": "description",
    "Quantity": "quantity",
    "InvoiceDate": "invoice_date",
    "Price": "price",
    "Customer ID": "customer_id",
    "Country": "country",
}


def _map_raw_columns(df: pd.DataFrame) -> pd.DataFrame:
    return df.rename(columns=_RAW_RENAME)


def clean_transactions(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df = df.dropna(subset=["customer_id"])
    df = df[(df["quantity"] > 0) & (df["price"] > 0)]
    df["customer_id"] = df["customer_id"].astype(int)
    for col in ("invoice", "stock_code", "description", "country"):
        df[col] = df[col].astype(str)
    df["quantity"] = df["quantity"].astype(int)
    df["price"] = df["price"].astype(float)
    df["invoice_date"] = pd.to_datetime(df["invoice_date"])
    df["line_revenue"] = df["quantity"] * df["price"]
    return df[TRANSACTION_COLUMNS].reset_index(drop=True)


def load_transactions() -> pd.DataFrame:
    if RAW_CSV.exists():
        raw = _map_raw_columns(pd.read_csv(RAW_CSV))
    else:
        raw = generate_transactions()
    return clean_transactions(raw)


def get_duckdb_connection(transactions: pd.DataFrame) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect(database=":memory:")
    con.register("transactions", transactions)
    return con
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `pytest tests/test_data.py -q`
Expected: PASS (4 passed).

- [ ] **Step 6: Commit**

```bash
git add src/cip/data/generate.py src/cip/data/loader.py tests/test_data.py
git commit -m "feat(data): synthetic generator, cleaner, loader, and duckdb connection"
```

---

### Task 2: SQL layer — cohort retention, customer features, LTV (window functions)

**Files:**
- Create: `sql/cohort_retention.sql`
- Create: `sql/customer_features.sql`
- Create: `sql/ltv.sql`
- Create: `src/cip/sql_layer/analytics.py`
- Test: `tests/test_sql_layer.py`

**Interfaces:**
- Consumes: `get_duckdb_connection` (Task 1); a connection with relation `transactions`.
- Produces:
  - `run_sql_file(con, path) -> pandas.DataFrame`.
  - `cohort_retention(con) -> pandas.DataFrame` columns: `cohort_month, months_since (int), active_customers (int), cohort_size (int), retention_rate (float)`.
  - `customer_features(con) -> pandas.DataFrame` columns: `customer_id (int), recency_days (int), frequency (int), monetary (float), avg_order_value (float), tenure_days (int)`.
  - `customer_order_ltv(con) -> pandas.DataFrame` columns: `customer_id, invoice, order_date, order_revenue (float), order_seq (int), cumulative_revenue (float)`.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_sql_layer.py
from cip.sql_layer.analytics import cohort_retention, customer_features, customer_order_ltv


def test_customer_features_columns(features):
    expected = {
        "customer_id",
        "recency_days",
        "frequency",
        "monetary",
        "avg_order_value",
        "tenure_days",
    }
    assert expected.issubset(set(features.columns))
    assert (features["recency_days"] >= 0).all()
    assert (features["frequency"] >= 1).all()


def test_cohort_month_zero_is_full_retention(con):
    coh = cohort_retention(con)
    m0 = coh[coh["months_since"] == 0]
    assert (m0["retention_rate"] > 0.999).all()


def test_ltv_cumulative_is_monotonic(con):
    ltv = customer_order_ltv(con)
    sample = ltv[ltv["customer_id"] == ltv["customer_id"].iloc[0]].sort_values("order_seq")
    diffs = sample["cumulative_revenue"].diff().dropna()
    assert (diffs >= -1e-9).all()
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_sql_layer.py -q`
Expected: FAIL — `cip.sql_layer.analytics` does not exist.

- [ ] **Step 3: Write `sql/cohort_retention.sql`**

```sql
WITH first_purchase AS (
    SELECT customer_id, date_trunc('month', min(invoice_date)) AS cohort_month
    FROM transactions
    GROUP BY customer_id
),
activity AS (
    SELECT DISTINCT customer_id, date_trunc('month', invoice_date) AS activity_month
    FROM transactions
),
joined AS (
    SELECT f.cohort_month,
           a.customer_id,
           date_diff('month', f.cohort_month, a.activity_month) AS months_since
    FROM first_purchase f
    JOIN activity a ON f.customer_id = a.customer_id
),
cohort_size AS (
    SELECT cohort_month, count(*) AS cohort_size
    FROM first_purchase
    GROUP BY cohort_month
)
SELECT j.cohort_month,
       j.months_since,
       count(DISTINCT j.customer_id) AS active_customers,
       cs.cohort_size,
       count(DISTINCT j.customer_id) * 1.0 / cs.cohort_size AS retention_rate
FROM joined j
JOIN cohort_size cs ON j.cohort_month = cs.cohort_month
GROUP BY j.cohort_month, j.months_since, cs.cohort_size
ORDER BY j.cohort_month, j.months_since;
```

- [ ] **Step 4: Write `sql/customer_features.sql`**

```sql
WITH orders AS (
    SELECT customer_id,
           invoice,
           min(invoice_date) AS order_date,
           sum(line_revenue) AS order_revenue
    FROM transactions
    GROUP BY customer_id, invoice
),
agg AS (
    SELECT customer_id,
           max(order_date) AS last_order,
           min(order_date) AS first_order,
           count(*)        AS frequency,
           sum(order_revenue) AS monetary,
           avg(order_revenue) AS avg_order_value
    FROM orders
    GROUP BY customer_id
)
SELECT customer_id,
       date_diff('day', last_order, (SELECT max(invoice_date) FROM transactions)) AS recency_days,
       frequency,
       monetary,
       avg_order_value,
       date_diff('day', first_order, (SELECT max(invoice_date) FROM transactions)) AS tenure_days
FROM agg
ORDER BY customer_id;
```

- [ ] **Step 5: Write `sql/ltv.sql`** (demonstrates `row_number()` and a running-sum window)

```sql
WITH order_rev AS (
    SELECT customer_id,
           invoice,
           min(invoice_date) AS order_date,
           sum(line_revenue) AS order_revenue
    FROM transactions
    GROUP BY customer_id, invoice
)
SELECT customer_id,
       invoice,
       order_date,
       order_revenue,
       row_number() OVER (PARTITION BY customer_id ORDER BY order_date, invoice) AS order_seq,
       sum(order_revenue) OVER (
           PARTITION BY customer_id ORDER BY order_date, invoice
           ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
       ) AS cumulative_revenue
FROM order_rev
ORDER BY customer_id, order_seq;
```

- [ ] **Step 6: Implement `src/cip/sql_layer/analytics.py`**

```python
from pathlib import Path

import duckdb
import pandas as pd

from cip.config import SQL_DIR


def run_sql_file(con: duckdb.DuckDBPyConnection, path: Path) -> pd.DataFrame:
    sql = Path(path).read_text()
    return con.execute(sql).fetchdf()


def cohort_retention(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    return run_sql_file(con, SQL_DIR / "cohort_retention.sql")


def customer_features(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    df = run_sql_file(con, SQL_DIR / "customer_features.sql")
    df["recency_days"] = df["recency_days"].astype(int)
    df["tenure_days"] = df["tenure_days"].astype(int)
    df["frequency"] = df["frequency"].astype(int)
    return df


def customer_order_ltv(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    return run_sql_file(con, SQL_DIR / "ltv.sql")
```

- [ ] **Step 7: Run tests to verify they pass**

Run: `pytest tests/test_sql_layer.py -q`
Expected: PASS (3 passed).

- [ ] **Step 8: Commit**

```bash
git add sql/ src/cip/sql_layer/analytics.py tests/test_sql_layer.py
git commit -m "feat(sql): duckdb cohort, customer-feature, and windowed LTV queries"
```

---

### Task 3: Segmentation — RFM matrix, defensible k (elbow/silhouette/gap), K-Means, profile

**Files:**
- Create: `src/cip/segmentation/kmeans_segments.py`
- Test: `tests/test_segmentation.py`

**Interfaces:**
- Consumes: `customer_features` DataFrame (Task 2) with columns `customer_id, recency_days, frequency, monetary`.
- Produces:
  - `RFM_COLUMNS: list[str] = ["recency_days", "frequency", "monetary"]`.
  - `build_rfm(features) -> pandas.DataFrame` indexed by `customer_id`, columns `RFM_COLUMNS`.
  - `prepare_matrix(rfm) -> numpy.ndarray` (log1p on frequency+monetary, then standardized).
  - `evaluate_k(X, k_values, seed=42, n_ref=5) -> pandas.DataFrame` columns `k (int), inertia (float), silhouette (float), gap (float)`.
  - `recommend_k(scores) -> int` (argmax silhouette).
  - `fit_segments(X, k, seed=42) -> tuple[KMeans, numpy.ndarray]`.
  - `segment_profile(rfm, labels) -> pandas.DataFrame` columns `segment (int), size (int), recency_days, frequency, monetary, label (str)`.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_segmentation.py
import numpy as np
from cip.segmentation.kmeans_segments import (
    RFM_COLUMNS,
    build_rfm,
    prepare_matrix,
    evaluate_k,
    recommend_k,
    fit_segments,
    segment_profile,
)


def test_build_rfm_shape(features):
    rfm = build_rfm(features)
    assert list(rfm.columns) == RFM_COLUMNS
    assert rfm.index.name == "customer_id"


def test_evaluate_k_reports_every_k(features):
    X = prepare_matrix(build_rfm(features))
    scores = evaluate_k(X, k_values=range(2, 5), seed=42, n_ref=3)
    assert set(scores["k"]) == {2, 3, 4}
    assert scores["silhouette"].notna().all()


def test_recommend_k_in_range(features):
    X = prepare_matrix(build_rfm(features))
    scores = evaluate_k(X, k_values=range(2, 5), seed=42, n_ref=3)
    assert recommend_k(scores) in {2, 3, 4}


def test_fit_and_profile(features):
    rfm = build_rfm(features)
    X = prepare_matrix(rfm)
    model, labels = fit_segments(X, k=3, seed=42)
    assert len(np.unique(labels)) == 3
    prof = segment_profile(rfm, labels)
    assert len(prof) == 3
    assert "label" in prof.columns
    assert prof["size"].sum() == len(rfm)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_segmentation.py -q`
Expected: FAIL — module missing.

- [ ] **Step 3: Implement `src/cip/segmentation/kmeans_segments.py`**

```python
from typing import Iterable

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

RFM_COLUMNS = ["recency_days", "frequency", "monetary"]
_SEGMENT_NAMES = ["Champions", "Loyal", "Potential", "At-Risk", "Hibernating", "Low-Value"]


def build_rfm(features: pd.DataFrame) -> pd.DataFrame:
    return features.set_index("customer_id")[RFM_COLUMNS].copy()


def prepare_matrix(rfm: pd.DataFrame) -> np.ndarray:
    X = rfm.copy()
    X["frequency"] = np.log1p(X["frequency"].clip(lower=0))
    X["monetary"] = np.log1p(X["monetary"].clip(lower=0))
    return StandardScaler().fit_transform(X.values)


def _reference_log_inertia(X: np.ndarray, k: int, seed: int, n_ref: int) -> float:
    rng = np.random.default_rng(seed)
    mins, maxs = X.min(axis=0), X.max(axis=0)
    logs = []
    for _ in range(n_ref):
        ref = rng.uniform(mins, maxs, size=X.shape)
        km = KMeans(n_clusters=k, random_state=seed, n_init=10).fit(ref)
        logs.append(np.log(max(km.inertia_, 1e-12)))
    return float(np.mean(logs))


def evaluate_k(
    X: np.ndarray, k_values: Iterable[int], seed: int = 42, n_ref: int = 5
) -> pd.DataFrame:
    rows = []
    for k in k_values:
        km = KMeans(n_clusters=k, random_state=seed, n_init=10).fit(X)
        sil = float(silhouette_score(X, km.labels_)) if k > 1 else float("nan")
        gap = _reference_log_inertia(X, k, seed, n_ref) - np.log(max(km.inertia_, 1e-12))
        rows.append(
            {"k": int(k), "inertia": float(km.inertia_), "silhouette": sil, "gap": float(gap)}
        )
    return pd.DataFrame(rows)


def recommend_k(scores: pd.DataFrame) -> int:
    valid = scores.dropna(subset=["silhouette"])
    return int(valid.loc[valid["silhouette"].idxmax(), "k"])


def fit_segments(X: np.ndarray, k: int, seed: int = 42):
    km = KMeans(n_clusters=k, random_state=seed, n_init=10).fit(X)
    return km, km.labels_


def segment_profile(rfm: pd.DataFrame, labels: np.ndarray) -> pd.DataFrame:
    df = rfm.copy()
    df["segment"] = labels
    prof = (
        df.groupby("segment")
        .agg(
            size=("recency_days", "size"),
            recency_days=("recency_days", "mean"),
            frequency=("frequency", "mean"),
            monetary=("monetary", "mean"),
        )
        .reset_index()
    )
    ranked = prof.sort_values("monetary", ascending=False).reset_index(drop=True)
    ranked["label"] = [
        _SEGMENT_NAMES[i] if i < len(_SEGMENT_NAMES) else f"Segment {i}" for i in range(len(ranked))
    ]
    return ranked.sort_values("segment").reset_index(drop=True)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_segmentation.py -q`
Expected: PASS (4 passed).

- [ ] **Step 5: Commit**

```bash
git add src/cip/segmentation/kmeans_segments.py tests/test_segmentation.py
git commit -m "feat(segmentation): RFM K-Means with elbow/silhouette/gap k-selection"
```

---

### Task 4: Scoring — leakage-safe churn dataset, logistic model, cost-based threshold

**Files:**
- Create: `src/cip/scoring/churn_model.py`
- Test: `tests/test_scoring.py`

**Interfaces:**
- Consumes: cleaned `transactions` DataFrame (Task 1).
- Produces:
  - `CHURN_FEATURES: list[str] = ["recency_days", "frequency", "monetary", "avg_order_value", "tenure_days"]`.
  - `make_churn_dataset(transactions, cutoff, horizon_days=90) -> tuple[pandas.DataFrame, pandas.Series]` — `X` indexed by `customer_id` with `CHURN_FEATURES`; `y` is int 0/1 (1 = churned).
  - `build_pipeline(seed=42) -> sklearn.pipeline.Pipeline` (StandardScaler + LogisticRegression), unfitted; reused by the evaluation layer.
  - `train_churn_model(X, y, seed=42) -> Pipeline` (fitted).
  - `predict_churn_proba(model, X) -> numpy.ndarray` (P(churn)).
  - `threshold_sweep(y_true, proba, cost_fp, cost_fn) -> pandas.DataFrame` columns `threshold (float), expected_cost (float), precision (float), recall (float)`.
  - `choose_threshold(sweep) -> float` (min expected cost).
  - `decide(proba, threshold) -> numpy.ndarray` (int 0/1; 1 = intervene).

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_scoring.py
import numpy as np
import pandas as pd
from cip.scoring.churn_model import (
    CHURN_FEATURES,
    make_churn_dataset,
    build_pipeline,
    train_churn_model,
    predict_churn_proba,
    threshold_sweep,
    choose_threshold,
    decide,
)


def _cutoff(transactions):
    return transactions["invoice_date"].max() - pd.Timedelta(days=120)


def test_make_churn_dataset_is_binary(transactions):
    X, y = make_churn_dataset(transactions, cutoff=_cutoff(transactions), horizon_days=90)
    assert list(X.columns) == CHURN_FEATURES
    assert set(y.unique()).issubset({0, 1})
    assert len(set(y.unique())) == 2  # both classes present


def test_proba_in_unit_interval(transactions):
    X, y = make_churn_dataset(transactions, cutoff=_cutoff(transactions))
    model = train_churn_model(X, y)
    proba = predict_churn_proba(model, X)
    assert proba.shape[0] == len(X)
    assert (proba >= 0).all() and (proba <= 1).all()


def test_threshold_and_decision(transactions):
    X, y = make_churn_dataset(transactions, cutoff=_cutoff(transactions))
    model = train_churn_model(X, y)
    proba = predict_churn_proba(model, X)
    sweep = threshold_sweep(y.values, proba, cost_fp=1.0, cost_fn=5.0)
    assert {"threshold", "expected_cost", "precision", "recall"}.issubset(sweep.columns)
    t = choose_threshold(sweep)
    assert 0.0 < t < 1.0
    d = decide(proba, t)
    assert set(np.unique(d)).issubset({0, 1})


def test_build_pipeline_is_unfitted():
    pipe = build_pipeline()
    assert pipe.steps[-1][0] == "clf"
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_scoring.py -q`
Expected: FAIL — module missing.

- [ ] **Step 3: Implement `src/cip/scoring/churn_model.py`**

```python
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

CHURN_FEATURES = ["recency_days", "frequency", "monetary", "avg_order_value", "tenure_days"]


def make_churn_dataset(transactions: pd.DataFrame, cutoff, horizon_days: int = 90):
    """Temporal split: features from pre-cutoff behaviour predict whether the
    customer buys again within `horizon_days` after cutoff. Avoids label leakage.
    """
    cutoff = pd.Timestamp(cutoff)
    horizon_end = cutoff + pd.Timedelta(days=horizon_days)
    pre = transactions[transactions["invoice_date"] < cutoff]
    post = transactions[
        (transactions["invoice_date"] >= cutoff) & (transactions["invoice_date"] < horizon_end)
    ]

    orders = (
        pre.groupby(["customer_id", "invoice"])
        .agg(order_date=("invoice_date", "min"), order_revenue=("line_revenue", "sum"))
        .reset_index()
    )
    feat = (
        orders.groupby("customer_id")
        .agg(
            last_order=("order_date", "max"),
            first_order=("order_date", "min"),
            frequency=("invoice", "nunique"),
            monetary=("order_revenue", "sum"),
            avg_order_value=("order_revenue", "mean"),
        )
        .reset_index()
    )
    feat["recency_days"] = (cutoff - feat["last_order"]).dt.days.astype(int)
    feat["tenure_days"] = (cutoff - feat["first_order"]).dt.days.astype(int)

    active_after = set(post["customer_id"].unique())
    feat["churned"] = (~feat["customer_id"].isin(active_after)).astype(int)

    feat = feat.set_index("customer_id")
    return feat[CHURN_FEATURES], feat["churned"]


def build_pipeline(seed: int = 42) -> Pipeline:
    return Pipeline(
        [
            ("scaler", StandardScaler()),
            ("clf", LogisticRegression(max_iter=1000, random_state=seed)),
        ]
    )


def train_churn_model(X: pd.DataFrame, y: pd.Series, seed: int = 42) -> Pipeline:
    return build_pipeline(seed).fit(X, y)


def predict_churn_proba(model: Pipeline, X: pd.DataFrame) -> np.ndarray:
    return model.predict_proba(X)[:, 1]


def threshold_sweep(y_true, proba, cost_fp: float, cost_fn: float) -> pd.DataFrame:
    y_true = np.asarray(y_true)
    proba = np.asarray(proba)
    rows = []
    for t in np.linspace(0.05, 0.95, 19):
        pred = (proba >= t).astype(int)
        tp = int(((pred == 1) & (y_true == 1)).sum())
        fp = int(((pred == 1) & (y_true == 0)).sum())
        fn = int(((pred == 0) & (y_true == 1)).sum())
        precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        rows.append(
            {
                "threshold": round(float(t), 3),
                "expected_cost": float(cost_fp * fp + cost_fn * fn),
                "precision": float(precision),
                "recall": float(recall),
            }
        )
    return pd.DataFrame(rows)


def choose_threshold(sweep: pd.DataFrame) -> float:
    return float(sweep.loc[sweep["expected_cost"].idxmin(), "threshold"])


def decide(proba, threshold: float) -> np.ndarray:
    return (np.asarray(proba) >= threshold).astype(int)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_scoring.py -q`
Expected: PASS (4 passed).

- [ ] **Step 5: Commit**

```bash
git add src/cip/scoring/churn_model.py tests/test_scoring.py
git commit -m "feat(scoring): leakage-safe churn model with cost-based threshold"
```

---

### Task 5: Action — user-item matrix, item KNN (cosine), next-best-item recommender

**Files:**
- Create: `src/cip/action/recommender.py`
- Test: `tests/test_action.py`

**Interfaces:**
- Consumes: cleaned `transactions` DataFrame (Task 1).
- Produces:
  - `UserItemData` dataclass with `matrix: numpy.ndarray` (users × items), `customer_ids: list[int]`, `stock_codes: list[str]`.
  - `build_user_item(transactions) -> UserItemData`.
  - `fit_item_neighbors(data, metric="cosine", n_neighbors=20) -> sklearn.neighbors.NearestNeighbors` (fitted on items).
  - `recommend(data, model, customer_id, n=5) -> list[str]` (stock_codes not already owned).

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_action.py
from cip.action.recommender import build_user_item, fit_item_neighbors, recommend


def test_user_item_shape(transactions):
    data = build_user_item(transactions)
    assert data.matrix.shape[0] == len(data.customer_ids)
    assert data.matrix.shape[1] == len(data.stock_codes)


def test_recommend_excludes_owned(transactions):
    data = build_user_item(transactions)
    model = fit_item_neighbors(data, metric="cosine", n_neighbors=10)
    cid = data.customer_ids[0]
    recs = recommend(data, model, cid, n=5)
    assert len(recs) <= 5
    u = data.customer_ids.index(cid)
    owned = {data.stock_codes[i] for i in range(len(data.stock_codes)) if data.matrix[u, i] > 0}
    assert all(r not in owned for r in recs)
    assert all(r in data.stock_codes for r in recs)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_action.py -q`
Expected: FAIL — module missing.

- [ ] **Step 3: Implement `src/cip/action/recommender.py`**

```python
from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.neighbors import NearestNeighbors


@dataclass
class UserItemData:
    matrix: np.ndarray  # users x items
    customer_ids: list
    stock_codes: list


def build_user_item(transactions: pd.DataFrame) -> UserItemData:
    pivot = transactions.pivot_table(
        index="customer_id", columns="stock_code", values="quantity", aggfunc="sum", fill_value=0
    )
    return UserItemData(
        matrix=pivot.values.astype(float),
        customer_ids=list(pivot.index),
        stock_codes=list(pivot.columns),
    )


def fit_item_neighbors(
    data: UserItemData, metric: str = "cosine", n_neighbors: int = 20
) -> NearestNeighbors:
    item_matrix = data.matrix.T  # items x users
    n = min(n_neighbors, item_matrix.shape[0])
    model = NearestNeighbors(metric=metric, n_neighbors=n)
    model.fit(item_matrix)
    return model


def recommend(data: UserItemData, model: NearestNeighbors, customer_id: int, n: int = 5) -> list:
    if customer_id not in data.customer_ids:
        return []
    u = data.customer_ids.index(customer_id)
    owned_idx = set(np.where(data.matrix[u] > 0)[0].tolist())
    if not owned_idx:
        return []
    item_matrix = data.matrix.T
    scores: dict[int, float] = {}
    for i in owned_idx:
        dist, idx = model.kneighbors(item_matrix[i].reshape(1, -1))
        for d, j in zip(dist[0], idx[0]):
            j = int(j)
            if j in owned_idx:
                continue
            scores[j] = scores.get(j, 0.0) + (1.0 - float(d))  # cosine sim
    ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)[:n]
    return [data.stock_codes[j] for j, _ in ranked]
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_action.py -q`
Expected: PASS (2 passed).

- [ ] **Step 5: Commit**

```bash
git add src/cip/action/recommender.py tests/test_action.py
git commit -m "feat(action): item-KNN cosine next-best-item recommender"
```

---

### Task 6: Evaluation — cross-validation, paired hypothesis test, bootstrap CI

**Files:**
- Create: `src/cip/evaluation/stats.py`
- Test: `tests/test_evaluation.py`

**Interfaces:**
- Consumes: any sklearn estimator + `X, y` (e.g. `build_pipeline()` and the churn dataset from Task 4).
- Produces:
  - `cross_val_scores(estimator, X, y, cv=5, scoring="roc_auc", seed=42) -> numpy.ndarray` (length `cv`).
  - `compare_models(baseline_scores, candidate_scores, alpha=0.05) -> dict` with keys `mean_baseline, mean_candidate, mean_diff, t_stat, p_value, significant (bool)`.
  - `bootstrap_ci(data, n_boot=2000, ci=0.95, seed=42) -> tuple[float, float]` (CI of the mean).

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_evaluation.py
import numpy as np
from cip.evaluation.stats import cross_val_scores, compare_models, bootstrap_ci


def test_cross_val_scores_length():
    from sklearn.linear_model import LogisticRegression
    from sklearn.datasets import make_classification

    X, y = make_classification(n_samples=200, random_state=0)
    scores = cross_val_scores(LogisticRegression(max_iter=500), X, y, cv=4)
    assert len(scores) == 4
    assert (scores >= 0).all() and (scores <= 1).all()


def test_compare_models_detects_difference():
    baseline = np.array([0.50, 0.51, 0.49, 0.50, 0.52])
    candidate = np.array([0.70, 0.72, 0.68, 0.71, 0.69])
    result = compare_models(baseline, candidate, alpha=0.05)
    assert result["mean_diff"] > 0
    assert result["significant"] is True
    assert "p_value" in result


def test_bootstrap_ci_brackets_mean():
    data = np.array([0.70, 0.72, 0.68, 0.71, 0.69])
    lo, hi = bootstrap_ci(data, n_boot=1000, ci=0.95, seed=42)
    assert lo <= data.mean() <= hi
    assert lo <= hi
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_evaluation.py -q`
Expected: FAIL — module missing.

- [ ] **Step 3: Implement `src/cip/evaluation/stats.py`**

```python
import numpy as np
from scipy import stats
from sklearn.model_selection import StratifiedKFold, cross_val_score


def cross_val_scores(
    estimator, X, y, cv: int = 5, scoring: str = "roc_auc", seed: int = 42
) -> np.ndarray:
    skf = StratifiedKFold(n_splits=cv, shuffle=True, random_state=seed)
    return cross_val_score(estimator, X, y, cv=skf, scoring=scoring)


def compare_models(baseline_scores, candidate_scores, alpha: float = 0.05) -> dict:
    baseline_scores = np.asarray(baseline_scores)
    candidate_scores = np.asarray(candidate_scores)
    t_stat, p_value = stats.ttest_rel(candidate_scores, baseline_scores)
    return {
        "mean_baseline": float(baseline_scores.mean()),
        "mean_candidate": float(candidate_scores.mean()),
        "mean_diff": float(candidate_scores.mean() - baseline_scores.mean()),
        "t_stat": float(t_stat),
        "p_value": float(p_value),
        "significant": bool(p_value < alpha),
    }


def bootstrap_ci(data, n_boot: int = 2000, ci: float = 0.95, seed: int = 42) -> tuple[float, float]:
    data = np.asarray(data)
    rng = np.random.default_rng(seed)
    means = np.array([rng.choice(data, size=len(data), replace=True).mean() for _ in range(n_boot)])
    lo = float(np.percentile(means, (1 - ci) / 2 * 100))
    hi = float(np.percentile(means, (1 + ci) / 2 * 100))
    return lo, hi
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_evaluation.py -q`
Expected: PASS (3 passed).

- [ ] **Step 5: Commit**

```bash
git add src/cip/evaluation/stats.py tests/test_evaluation.py
git commit -m "feat(evaluation): cross-val, paired t-test model comparison, bootstrap CI"
```

---

### Task 7: Pipeline runner — materialize all artifacts + run the evaluation gate

**Files:**
- Create: `src/cip/pipeline.py`
- Create: `scripts/run_pipeline.py`
- Test: `tests/test_pipeline.py`

**Interfaces:**
- Consumes: every module above.
- Produces:
  - `run(output_dir, transactions=None, k_values=range(2, 9)) -> dict` that writes to `output_dir`:
    - `cohort_retention.parquet`
    - `customer_features.parquet` (base features **plus** `segment (int)`, `segment_label (str)`, `churn_proba (float)`, `decision (int)`)
    - `segment_profile.parquet`
    - `k_scores.parquet`
    - `evaluation.json` (keys: `chosen_k`, `threshold`, `model_comparison` (the `compare_models` dict), `auc_ci` `[lo, hi]`)
  - returns a dict with those same paths/values.
  - `scripts/run_pipeline.py` calls `run(PROCESSED_DIR)` and prints the evaluation summary.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_pipeline.py
import json
import pandas as pd
from cip.pipeline import run
from cip.data.generate import generate_transactions
from cip.data.loader import clean_transactions


def test_run_writes_all_artifacts(tmp_path):
    tx = clean_transactions(generate_transactions(n_customers=300, seed=1))
    result = run(tmp_path, transactions=tx, k_values=range(2, 5))

    for name in [
        "cohort_retention.parquet",
        "customer_features.parquet",
        "segment_profile.parquet",
        "k_scores.parquet",
        "evaluation.json",
    ]:
        assert (tmp_path / name).exists(), name

    feats = pd.read_parquet(tmp_path / "customer_features.parquet")
    for col in ["segment", "segment_label", "churn_proba", "decision"]:
        assert col in feats.columns

    evaluation = json.loads((tmp_path / "evaluation.json").read_text())
    assert "model_comparison" in evaluation
    assert evaluation["chosen_k"] in {2, 3, 4}
    assert 0.0 < evaluation["threshold"] < 1.0
    assert result["chosen_k"] == evaluation["chosen_k"]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_pipeline.py -q`
Expected: FAIL — `cip.pipeline` does not exist.

- [ ] **Step 3: Implement `src/cip/pipeline.py`**

```python
import json
from pathlib import Path

import pandas as pd
from sklearn.dummy import DummyClassifier

from cip.config import PROCESSED_DIR
from cip.data.loader import get_duckdb_connection, load_transactions
from cip.sql_layer.analytics import cohort_retention, customer_features
from cip.segmentation.kmeans_segments import (
    build_rfm,
    prepare_matrix,
    evaluate_k,
    recommend_k,
    fit_segments,
    segment_profile,
)
from cip.scoring.churn_model import (
    make_churn_dataset,
    build_pipeline,
    train_churn_model,
    predict_churn_proba,
    threshold_sweep,
    choose_threshold,
    decide,
    CHURN_FEATURES,
)
from cip.evaluation.stats import cross_val_scores, compare_models, bootstrap_ci


def run(output_dir, transactions: pd.DataFrame | None = None, k_values=range(2, 9)) -> dict:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    tx = transactions if transactions is not None else load_transactions()
    con = get_duckdb_connection(tx)

    # --- SQL layer artifacts ---
    cohort = cohort_retention(con)
    feats = customer_features(con)
    cohort.to_parquet(output_dir / "cohort_retention.parquet", index=False)

    # --- Segmentation ---
    rfm = build_rfm(feats)
    X_seg = prepare_matrix(rfm)
    k_scores = evaluate_k(X_seg, k_values=k_values, seed=42, n_ref=5)
    chosen_k = recommend_k(k_scores)
    _, labels = fit_segments(X_seg, chosen_k, seed=42)
    profile = segment_profile(rfm, labels)
    seg_map = dict(zip(rfm.index.tolist(), labels.tolist()))
    label_map = dict(zip(profile["segment"], profile["label"]))
    k_scores.to_parquet(output_dir / "k_scores.parquet", index=False)
    profile.to_parquet(output_dir / "segment_profile.parquet", index=False)

    # --- Scoring (churn) ---
    cutoff = tx["invoice_date"].max() - pd.Timedelta(days=120)
    X_churn, y_churn = make_churn_dataset(tx, cutoff=cutoff, horizon_days=90)
    model = train_churn_model(X_churn, y_churn, seed=42)
    proba = predict_churn_proba(model, X_churn)
    sweep = threshold_sweep(y_churn.values, proba, cost_fp=1.0, cost_fn=5.0)
    threshold = choose_threshold(sweep)
    decisions = decide(proba, threshold)
    proba_map = dict(zip(X_churn.index.tolist(), proba.tolist()))
    dec_map = dict(zip(X_churn.index.tolist(), decisions.tolist()))

    # --- Evaluation gate: candidate model vs a stratified baseline ---
    candidate_scores = cross_val_scores(
        build_pipeline(), X_churn, y_churn, cv=5, scoring="roc_auc", seed=42
    )
    baseline_scores = cross_val_scores(
        DummyClassifier(strategy="stratified", random_state=42),
        X_churn,
        y_churn,
        cv=5,
        scoring="roc_auc",
        seed=42,
    )
    comparison = compare_models(baseline_scores, candidate_scores)
    auc_lo, auc_hi = bootstrap_ci(candidate_scores, n_boot=2000, ci=0.95, seed=42)

    # --- Enriched customer table for the dashboard ---
    enriched = feats.copy()
    enriched["segment"] = enriched["customer_id"].map(seg_map).astype("Int64")
    enriched["segment_label"] = enriched["segment"].map(label_map)
    enriched["churn_proba"] = enriched["customer_id"].map(proba_map)
    enriched["decision"] = enriched["customer_id"].map(dec_map).astype("Int64")
    enriched.to_parquet(output_dir / "customer_features.parquet", index=False)

    evaluation = {
        "chosen_k": int(chosen_k),
        "threshold": float(threshold),
        "model_comparison": comparison,
        "auc_ci": [auc_lo, auc_hi],
    }
    (output_dir / "evaluation.json").write_text(json.dumps(evaluation, indent=2))
    return evaluation


if __name__ == "__main__":
    print(json.dumps(run(PROCESSED_DIR), indent=2))
```

- [ ] **Step 4: Implement `scripts/run_pipeline.py`**

```python
import json

from cip.config import PROCESSED_DIR
from cip.pipeline import run

if __name__ == "__main__":
    evaluation = run(PROCESSED_DIR)
    print(f"Artifacts written to: {PROCESSED_DIR}")
    print(json.dumps(evaluation, indent=2))
```

- [ ] **Step 5: Run test to verify it passes**

Run: `pytest tests/test_pipeline.py -q`
Expected: PASS (1 passed).

- [ ] **Step 6: Run the full test suite**

Run: `pytest -q`
Expected: PASS (all tests across Tasks 1–7).

- [ ] **Step 7: Run the pipeline for real to produce artifacts**

Run: `python scripts/run_pipeline.py`
Expected: prints an `evaluation` JSON block and writes 5 files into `data/processed/`.

- [ ] **Step 8: Commit**

```bash
git add src/cip/pipeline.py scripts/run_pipeline.py tests/test_pipeline.py
git commit -m "feat(pipeline): end-to-end runner writing artifacts and evaluation gate"
```

---

### Task 8: Delivery — Streamlit dashboard and one-page business writeup

**Files:**
- Create: `app/dashboard.py`
- Create: `docs/business_recommendations.md`
- Create: `README.md`
- Test: `tests/test_dashboard_import.py`

**Interfaces:**
- Consumes: Parquet artifacts in `PROCESSED_DIR` (Task 7) and cleaned `transactions` (Task 1) for the live recommender.
- Produces: `main()` in `app/dashboard.py` (import-safe: no Streamlit call at import time).

- [ ] **Step 1: Write the failing import test**

```python
# tests/test_dashboard_import.py
import importlib.util
from pathlib import Path


def test_dashboard_has_main():
    path = Path(__file__).resolve().parents[1] / "app" / "dashboard.py"
    spec = importlib.util.spec_from_file_location("dashboard", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)  # must not error at import
    assert hasattr(module, "main")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_dashboard_import.py -q`
Expected: FAIL — `app/dashboard.py` does not exist.

- [ ] **Step 3: Implement `app/dashboard.py`**

```python
import json
from pathlib import Path

import pandas as pd
import streamlit as st

from cip.config import PROCESSED_DIR
from cip.data.loader import load_transactions
from cip.action.recommender import build_user_item, fit_item_neighbors, recommend


def _load_artifacts():
    cohort = pd.read_parquet(PROCESSED_DIR / "cohort_retention.parquet")
    feats = pd.read_parquet(PROCESSED_DIR / "customer_features.parquet")
    profile = pd.read_parquet(PROCESSED_DIR / "segment_profile.parquet")
    evaluation = json.loads((PROCESSED_DIR / "evaluation.json").read_text())
    return cohort, feats, profile, evaluation


def main():
    st.set_page_config(page_title="Customer Intelligence Platform", layout="wide")
    st.title("Customer Intelligence Platform")

    if not (PROCESSED_DIR / "evaluation.json").exists():
        st.warning("No artifacts found. Run `python scripts/run_pipeline.py` first.")
        return

    cohort, feats, profile, evaluation = _load_artifacts()

    st.header("1. Retention (cohort analysis)")
    heat = cohort.pivot(index="cohort_month", columns="months_since", values="retention_rate")
    st.dataframe(heat.style.format("{:.0%}"))

    st.header("2. Segments")
    st.dataframe(profile)
    st.bar_chart(profile.set_index("label")["size"])

    st.header("3. Churn scoring")
    st.metric("Cost-optimal decision threshold", f"{evaluation['threshold']:.2f}")
    st.bar_chart(feats["churn_proba"].dropna())
    flagged = int((feats["decision"] == 1).sum())
    st.write(f"Customers flagged for retention action: **{flagged}** of {len(feats)}")

    st.header("4. Next-best-item recommender")
    tx = load_transactions()
    data = build_user_item(tx)
    model = fit_item_neighbors(data, metric="cosine", n_neighbors=20)
    cid = st.selectbox("Customer", data.customer_ids)
    if st.button("Recommend"):
        st.write(recommend(data, model, cid, n=5))

    st.header("5. Evaluation gate")
    comp = evaluation["model_comparison"]
    st.write(
        f"Candidate AUC {comp['mean_candidate']:.3f} vs baseline "
        f"{comp['mean_baseline']:.3f} "
        f"(p = {comp['p_value']:.4f}, "
        f"significant = {comp['significant']})"
    )
    lo, hi = evaluation["auc_ci"]
    st.write(f"95% bootstrap CI for candidate AUC: [{lo:.3f}, {hi:.3f}]")
    st.caption("See docs/business_recommendations.md for the action plan.")


if __name__ == "__main__":
    main()
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_dashboard_import.py -q`
Expected: PASS (1 passed). (Requires `streamlit` installed via Task 0.)

- [ ] **Step 5: Write `docs/business_recommendations.md`** (one-pager; fill the bracketed figures from the pipeline's `evaluation.json` and `segment_profile.parquet`)

```markdown
# Customer Intelligence Platform — Business Recommendations (1 page)

## What we built
An end-to-end pipeline over the transaction dataset that (1) measures retention
by cohort, (2) groups customers into behavioural segments, (3) scores each
customer's probability of churning in the next 90 days, and (4) recommends the
next-best product per customer. Every number below is validated (cross-
validation + significance test + confidence interval), not a point estimate.

## Headline findings (fill from pipeline output)
- Month-1 retention averages **[X%]**; it drops to **[Y%]** by month 3 —
  the leak is early, so onboarding is where retention spend pays back.
- **[K]** segments emerge. The top segment ("Champions") is **[Z%]** of
  customers but **[W%]** of revenue.
- The churn model beats a stratified baseline: AUC **[candidate]** vs
  **[baseline]** (paired t-test p = **[p]**), 95% CI **[lo–hi]**.

## Recommended actions
1. **Champions / Loyal:** protect, don't discount. Early access + referral asks.
2. **At-Risk (high churn_proba, above threshold):** trigger a retention offer.
   The threshold **[t]** is chosen to minimise expected cost at a 5:1
   miss-vs-waste ratio; retune the ratio if margins change.
3. **Potential:** cross-sell using the KNN recommender's top item per customer.
4. **Hibernating:** win-back only if predicted value clears the offer cost.

## How to trust these numbers
Re-run `python scripts/run_pipeline.py`; every figure is reproducible with
`seed = 42`. Model claims are gated on a significance test, so we ship an
improvement only when it is statistically distinguishable from the baseline.
```

- [ ] **Step 6: Write `README.md`**

```markdown
# Customer Intelligence Platform

End-to-end customer analytics on one e-commerce transaction dataset:
cohort/LTV SQL, K-Means segmentation, churn scoring with a cost-based decision
threshold, a KNN recommender, and a statistically validated evaluation layer,
surfaced in a Streamlit dashboard.

## Quickstart
```bash
make setup            # editable install + dev deps
make test             # run the full pytest suite
make pipeline         # writes artifacts to data/processed/
make dashboard        # launch the Streamlit dashboard
```

## Real data (optional)
Runs on synthetic data out of the box. To use the real dataset, download the
UCI **Online Retail II** CSV, save it as `data/raw/online_retail_II.csv`, and
re-run `make pipeline` — the loader swaps it in automatically.

## Layers (teammate ownership)
1. Data + SQL — `src/cip/data`, `src/cip/sql_layer`, `sql/`
2. Segmentation — `src/cip/segmentation`
3. Scoring — `src/cip/scoring`
4. Action / recommender — `src/cip/action`
5. Evaluation — `src/cip/evaluation`
Integration — `src/cip/pipeline.py`, `app/dashboard.py`, `docs/`
```

- [ ] **Step 7: Run the full suite one last time**

Run: `pytest -q`
Expected: PASS (all tests, Tasks 1–8).

- [ ] **Step 8: Commit**

```bash
git add app/dashboard.py docs/business_recommendations.md README.md tests/test_dashboard_import.py
git commit -m "feat(delivery): streamlit dashboard, business writeup, and README"
```

---

## Self-Review

**1. Spec coverage.** Every requirement maps to a task:
- Data + SQL layer (cohort, retention/churn curves, window functions, LTV) → Tasks 1–2 (`ltv.sql` uses `row_number()` + running-sum window; `cohort_retention.sql` produces the retention curve).
- Segmentation with elbow/silhouette/gap → Task 3 (`evaluate_k` returns inertia/silhouette/gap; `recommend_k` selects defensibly).
- Scoring: churn propensity + explicit threshold/decision logic → Task 4 (`threshold_sweep` + `choose_threshold` + `decide`, cost-based).
- Action: KNN next-best-item with deliberate distance metric + demo UI → Task 5 (cosine metric, configurable) + dashboard section in Task 8.
- Evaluation: cross-validation + hypothesis test vs baseline + confidence intervals → Task 6 and wired into the pipeline gate in Task 7.
- Delivery: dashboard + one-page writeup → Task 8.

**2. Placeholder scan.** No `TODO`/`TBD` in code steps; the only bracketed placeholders are inside the *business writeup document* (numbers that are inherently data-dependent and printed by the pipeline) — acceptable, as flagged in the step.

**3. Type consistency.** Cross-checked names/signatures across tasks: `customer_features` columns match `RFM_COLUMNS` and `CHURN_FEATURES` usage; `build_pipeline` (Task 4) is the estimator consumed by `cross_val_scores` (Task 6) in the pipeline (Task 7); `UserItemData` fields used identically in Task 5 and the dashboard; `evaluate_k`/`recommend_k`/`fit_segments`/`segment_profile` return shapes align with the pipeline's `seg_map`/`label_map` construction; `compare_models` dict keys used in the dashboard match Task 6.

---

## Execution Handoff

**Plan complete and saved to `docs/superpowers/plans/2026-08-01-customer-intelligence-platform.md`. Two execution options:**

**1. Subagent-Driven (recommended)** — I dispatch a fresh subagent per task, review between tasks, fast iteration.

**2. Inline Execution** — Execute tasks in this session using executing-plans, batch execution with checkpoints.

**Which approach?**
