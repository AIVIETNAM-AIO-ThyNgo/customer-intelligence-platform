"""Synthetic retail simulation for tests and demonstrations—not business evidence."""

from __future__ import annotations

import numpy as np
import pandas as pd

_COUNTRIES = ["United Kingdom", "France", "Germany", "Spain", "Netherlands", "EIRE"]
_CATEGORY_NAMES = ["Kitchen", "Home", "Gift", "Stationery", "Seasonal", "Wellness"]
_START = pd.Timestamp("2022-01-01")
_END = pd.Timestamp("2025-12-31")


def _catalogue() -> pd.DataFrame:
    rows = []
    for category_id, category in enumerate(_CATEGORY_NAMES):
        for item in range(12):
            code = f"{category[:2].upper()}{category_id}{item:02d}"
            base_price = 4.0 + category_id * 3.5 + item * 1.25
            rows.append((code, f"{category} product {item + 1}", category, base_price))
    return pd.DataFrame(rows, columns=["stock_code", "description", "category", "base_price"])


def generate_transactions(n_customers: int = 2_000, seed: int = 42) -> pd.DataFrame:
    """Simulate heterogeneous customers, preferences, seasonality and returns.

    Churn is an emergent consequence of latent engagement and time-varying hazards;
    it is never assigned and then encoded directly into RFM features. Product affinity
    produces genuine, recoverable next-basket structure for recommender smoke tests.
    """

    if n_customers < 1:
        raise ValueError("n_customers must be positive")
    rng = np.random.default_rng(seed)
    products = _catalogue()
    rows: list[tuple] = []
    invoice_counter = 1
    total_days = (_END - _START).days
    segment_mix = np.array([0.18, 0.42, 0.28, 0.12])
    order_rates = np.array([0.030, 0.018, 0.010, 0.006])
    dropout_hazards = np.array([0.0008, 0.0016, 0.0030, 0.0050])

    for customer_id in range(10_000, 10_000 + n_customers):
        latent = int(rng.choice(4, p=segment_mix))
        signup_day = int(rng.integers(0, int(total_days * 0.55)))
        country = str(rng.choice(_COUNTRIES, p=[0.67, 0.08, 0.08, 0.05, 0.05, 0.07]))
        preferred = rng.choice(len(_CATEGORY_NAMES), size=2, replace=False)
        category_weights = np.full(len(_CATEGORY_NAMES), 0.04)
        category_weights[preferred[0]] = 0.60
        category_weights[preferred[1]] = 0.20
        category_weights /= category_weights.sum()
        day = signup_day
        engagement = float(rng.lognormal(mean=0.0, sigma=0.35))
        while day <= total_days:
            seasonal = 1.55 if (_START + pd.Timedelta(days=day)).month in (11, 12) else 1.0
            wait = max(3, int(rng.exponential(1 / (order_rates[latent] * engagement * seasonal))))
            day += wait
            if day > total_days:
                break
            # Apply the latent dropout hazard to this interval only. Applying it
            # repeatedly to total tenure would make almost every customer leave.
            if rng.random() < 1 - np.exp(-dropout_hazards[latent] * wait):
                break
            order_date = _START + pd.Timedelta(days=day)
            invoice = f"INV{invoice_counter:07d}"
            invoice_counter += 1
            chosen_category = int(rng.choice(len(_CATEGORY_NAMES), p=category_weights))
            category_products = products[products["category"] == _CATEGORY_NAMES[chosen_category]]
            basket_size = int(np.clip(rng.poisson(2.1) + 1, 1, 7))
            selected = category_products.sample(
                n=min(basket_size, len(category_products)),
                replace=False,
                random_state=int(rng.integers(0, 2**31 - 1)),
            )
            purchased_lines: list[tuple] = []
            for product in selected.itertuples(index=False):
                quantity = int(np.clip(rng.poisson(2.2) + 1, 1, 12))
                price = round(float(str(product.base_price)) * float(rng.lognormal(0, 0.05)), 2)
                line = (
                    invoice,
                    product.stock_code,
                    product.description,
                    quantity,
                    order_date,
                    price,
                    customer_id,
                    country,
                )
                rows.append(line)
                purchased_lines.append(line)
            if purchased_lines and rng.random() < 0.045:
                original = purchased_lines[int(rng.integers(0, len(purchased_lines)))]
                return_date = order_date + pd.Timedelta(days=int(rng.integers(2, 31)))
                if return_date <= _END:
                    rows.append(
                        (
                            f"C{invoice[3:]}",
                            original[1],
                            original[2],
                            -max(1, int(original[3] // 2)),
                            return_date,
                            original[5],
                            customer_id,
                            country,
                        )
                    )

    frame = pd.DataFrame(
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
    frame["invoice_date"] = pd.to_datetime(frame["invoice_date"])
    return frame.sort_values("invoice_date", kind="stable").reset_index(drop=True)
