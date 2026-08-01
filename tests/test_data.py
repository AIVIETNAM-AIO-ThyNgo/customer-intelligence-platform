import pandas as pd
from cip.data.generate import generate_transactions
from cip.data.loader import clean_transactions, load_transactions, get_duckdb_connection

RAW_COLS = {"invoice", "stock_code", "description", "quantity",
            "invoice_date", "price", "customer_id", "country"}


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
