from pathlib import Path

import duckdb
import pandas as pd

from cip.config import SQL_DIR


def run_sql_file(con: duckdb.DuckDBPyConnection, path: Path) -> pd.DataFrame:
    return con.execute(Path(path).read_text()).fetchdf()


def cohort_retention(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    return run_sql_file(con, SQL_DIR / "cohort_retention.sql")


def customer_features(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    frame = run_sql_file(con, SQL_DIR / "customer_features.sql")
    for column in ("recency_days", "tenure_days", "frequency"):
        frame[column] = frame[column].astype(int)
    return frame


def cumulative_customer_revenue(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    return run_sql_file(con, SQL_DIR / "cumulative_customer_revenue.sql")
