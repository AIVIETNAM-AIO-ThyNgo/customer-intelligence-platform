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
