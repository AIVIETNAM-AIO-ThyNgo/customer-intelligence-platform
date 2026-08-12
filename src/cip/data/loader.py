"""Explicit transaction-source loading."""

from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd

from cip.data.contracts import CleaningAudit
from cip.data.contracts import clean_transactions as _clean_transactions
from cip.data.generate import generate_transactions

_RAW_RENAME = {
    "Invoice": "invoice",
    "InvoiceNo": "invoice",
    "StockCode": "stock_code",
    "Description": "description",
    "Quantity": "quantity",
    "InvoiceDate": "invoice_date",
    "Price": "price",
    "UnitPrice": "price",
    "Customer ID": "customer_id",
    "CustomerID": "customer_id",
    "Country": "country",
}


def _read_uci(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"UCI source not found: {path}")
    suffix = path.suffix.lower()
    if suffix in {".xlsx", ".xls"}:
        sheets = pd.read_excel(path, sheet_name=None)
        if not sheets:
            raise ValueError(f"Workbook contains no sheets: {path}")
        return pd.concat(sheets.values(), ignore_index=True)
    if suffix == ".csv":
        return pd.read_csv(path)
    raise ValueError("UCI input must be an .xlsx, .xls or documented .csv conversion")


def load_transactions(
    source: str,
    *,
    path: Path | None = None,
    synthetic_customers: int = 2_000,
    seed: int = 42,
) -> tuple[pd.DataFrame, CleaningAudit]:
    """Load one explicitly selected source; silent fallback is prohibited."""

    if source == "synthetic":
        if path is not None:
            raise ValueError("path must not be provided for the synthetic source")
        raw = generate_transactions(n_customers=synthetic_customers, seed=seed)
    elif source == "uci":
        if path is None:
            raise ValueError("path is required for the UCI source")
        raw = _read_uci(Path(path))
    else:
        raise ValueError(f"Unsupported data source {source!r}; choose 'synthetic' or 'uci'")
    return _clean_transactions(raw.rename(columns=_RAW_RENAME))


def clean_transactions(frame: pd.DataFrame) -> pd.DataFrame:
    """Compatibility helper returning only the cleaned frame."""

    return _clean_transactions(frame)[0]


def get_duckdb_connection(transactions: pd.DataFrame) -> duckdb.DuckDBPyConnection:
    connection = duckdb.connect(database=":memory:")
    connection.register("transactions", transactions)
    return connection
