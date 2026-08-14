"""Transaction data contract and auditable cleaning policy."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import cast

import pandas as pd

RAW_COLUMNS = (
    "invoice",
    "stock_code",
    "description",
    "quantity",
    "invoice_date",
    "price",
    "customer_id",
    "country",
)
TRANSACTION_COLUMNS = (*RAW_COLUMNS, "is_return", "gross_revenue", "net_revenue", "line_revenue")


class DataContractError(ValueError):
    """Raised when source data cannot satisfy the canonical contract."""


@dataclass(frozen=True)
class CleaningAudit:
    input_rows: int
    output_rows: int
    missing_customer_rows: int
    invalid_date_rows: int
    invalid_price_rows: int
    zero_quantity_rows: int
    duplicate_rows: int
    return_rows: int
    cancellation_rows: int

    def to_dict(self) -> dict[str, int]:
        return asdict(self)


def validate_raw_schema(frame: pd.DataFrame) -> None:
    missing = sorted(set(RAW_COLUMNS).difference(frame.columns))
    if missing:
        raise DataContractError(f"Missing required transaction columns: {', '.join(missing)}")


def clean_transactions(frame: pd.DataFrame) -> tuple[pd.DataFrame, CleaningAudit]:
    """Clean transactions without discarding economically meaningful returns.

    Negative quantity and cancellation invoices are retained as net-negative lines.
    Invalid or zero prices, zero quantities, missing customer IDs, invalid timestamps,
    and exact duplicates are excluded and counted.
    """

    validate_raw_schema(frame)
    data = frame.loc[:, RAW_COLUMNS].copy()
    input_rows = len(data)
    missing_customer = data["customer_id"].isna()
    parsed_dates = pd.to_datetime(data["invoice_date"], errors="coerce")
    invalid_dates = parsed_dates.isna()
    prices = pd.to_numeric(data["price"], errors="coerce")
    invalid_prices = prices.isna() | (prices <= 0)
    quantities = pd.to_numeric(data["quantity"], errors="coerce")
    zero_quantities = quantities.isna() | (quantities == 0)
    keep = ~(missing_customer | invalid_dates | invalid_prices | zero_quantities)
    data = data.loc[keep].copy()
    data["invoice_date"] = parsed_dates.loc[keep]
    data["price"] = prices.loc[keep].astype(float)
    data["quantity"] = quantities.loc[keep].astype(int)
    before_dedup = len(data)
    data = data.drop_duplicates()
    duplicates = before_dedup - len(data)

    numeric_ids = pd.to_numeric(data["customer_id"], errors="coerce")
    if numeric_ids.isna().any():
        raise DataContractError(
            "customer_id contains non-numeric values after missing-value filtering"
        )
    data["customer_id"] = numeric_ids.astype("int64")
    for column in ("invoice", "stock_code", "description", "country"):
        data[column] = data[column].fillna("Unknown").astype(str).str.strip()
    cancellations = data["invoice"].str.upper().str.startswith("C")
    data["is_return"] = (data["quantity"] < 0) | cancellations
    data.loc[cancellations & (data["quantity"] > 0), "quantity"] *= -1
    data["gross_revenue"] = data["quantity"].clip(lower=0) * data["price"]
    data["net_revenue"] = data["quantity"] * data["price"]
    data["line_revenue"] = data["net_revenue"]  # compatibility alias, explicitly net
    projected = cast(pd.DataFrame, data.loc[:, TRANSACTION_COLUMNS])
    data = projected.sort_values(
        ["invoice_date", "invoice", "stock_code"], kind="stable"
    ).reset_index(drop=True)
    audit = CleaningAudit(
        input_rows=input_rows,
        output_rows=len(data),
        missing_customer_rows=int(missing_customer.sum()),
        invalid_date_rows=int(invalid_dates.sum()),
        invalid_price_rows=int(invalid_prices.sum()),
        zero_quantity_rows=int(zero_quantities.sum()),
        duplicate_rows=int(duplicates),
        return_rows=int(data["is_return"].sum()),
        cancellation_rows=int(cancellations.loc[keep].sum()),
    )
    if data.empty:
        raise DataContractError("No valid transaction rows remain after cleaning")
    return data, audit
