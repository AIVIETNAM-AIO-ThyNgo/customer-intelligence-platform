from pathlib import Path

import pandas as pd
import pytest

from cip.data.contracts import DataContractError, clean_transactions
from cip.data.generate import generate_transactions
from cip.data.loader import load_transactions


def test_synthetic_generator_is_deterministic_and_has_preference_signal():
    first = generate_transactions(80, seed=4)
    second = generate_transactions(80, seed=4)
    pd.testing.assert_frame_equal(first, second)
    assert first["stock_code"].nunique() > 20
    assert first["quantity"].lt(0).any()


def test_explicit_source_is_required_and_never_falls_back():
    with pytest.raises(ValueError, match="Unsupported data source"):
        load_transactions("automatic")
    with pytest.raises(ValueError, match="path is required"):
        load_transactions("uci")
    with pytest.raises(FileNotFoundError):
        load_transactions("uci", path=Path("does-not-exist.xlsx"))


def test_cleaning_retains_returns_and_audits_exclusions():
    raw = pd.DataFrame(
        [
            ("1", "A", "Alpha", 2, "2024-01-01", 10, 1, "UK"),
            ("C1", "A", "Alpha", -1, "2024-01-02", 10, 1, "UK"),
            ("2", "B", "Beta", 1, "bad", 5, 2, "UK"),
            ("3", "C", "Gamma", 0, "2024-01-03", 5, 3, "UK"),
        ],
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
    clean, audit = clean_transactions(raw)
    assert len(clean) == 2
    assert clean["net_revenue"].sum() == 10
    assert clean["gross_revenue"].sum() == 20
    assert audit.return_rows == 1
    assert audit.invalid_date_rows == 1
    assert audit.zero_quantity_rows == 1


def test_schema_errors_are_actionable():
    with pytest.raises(DataContractError, match="Missing required transaction columns"):
        clean_transactions(pd.DataFrame({"invoice": ["1"]}))
