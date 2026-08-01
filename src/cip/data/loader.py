import duckdb
import pandas as pd

from cip.config import RAW_CSV
from cip.data.generate import generate_transactions

TRANSACTION_COLUMNS = ["invoice", "stock_code", "description", "quantity",
                       "invoice_date", "price", "customer_id", "country",
                       "line_revenue"]

# Maps the real Online Retail II headers onto our canonical names.
_RAW_RENAME = {
    "Invoice": "invoice", "StockCode": "stock_code", "Description": "description",
    "Quantity": "quantity", "InvoiceDate": "invoice_date", "Price": "price",
    "Customer ID": "customer_id", "Country": "country",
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
