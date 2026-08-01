import numpy as np
import pandas as pd

_COUNTRIES = ["United Kingdom", "France", "Germany", "Spain",
              "Netherlands", "EIRE", "Portugal", "Belgium"]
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
    df = pd.DataFrame(rows, columns=["invoice", "stock_code", "description",
                                     "quantity", "invoice_date", "price",
                                     "customer_id", "country"])
    df["invoice_date"] = pd.to_datetime(df["invoice_date"])
    return df
