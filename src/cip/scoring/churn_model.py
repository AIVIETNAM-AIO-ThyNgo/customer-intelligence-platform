"""Temporal churn datasets, calibrated risk models and locked decision policies."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

CHURN_FEATURES = [
    "recency_days",
    "frequency",
    "monetary",
    "avg_order_value",
    "tenure_days",
    "return_rate",
    "purchase_days_90",
    "purchase_days_180",
]


@dataclass(frozen=True)
class TemporalSnapshots:
    train: pd.Timestamp
    validation: pd.Timestamp
    test: pd.Timestamp
    horizon_days: int

    def to_dict(self) -> dict[str, str | int]:
        return {
            "train": self.train.isoformat(),
            "validation": self.validation.isoformat(),
            "test": self.test.isoformat(),
            "horizon_days": self.horizon_days,
        }


@dataclass
class PlattCalibrator:
    model: LogisticRegression | None = None

    @staticmethod
    def _logit(probability: np.ndarray) -> np.ndarray:
        clipped = np.clip(probability, 1e-6, 1 - 1e-6)
        return np.log(clipped / (1 - clipped)).reshape(-1, 1)

    def fit(self, probability: np.ndarray, target: pd.Series | np.ndarray) -> PlattCalibrator:
        y = np.asarray(target)
        if np.unique(y).size < 2:
            self.model = None
            return self
        self.model = LogisticRegression(C=1e6, max_iter=1_000).fit(self._logit(probability), y)
        return self

    def predict(self, probability: np.ndarray) -> np.ndarray:
        if self.model is None:
            return np.asarray(probability, dtype=float)
        return self.model.predict_proba(self._logit(np.asarray(probability)))[:, 1]


def choose_temporal_snapshots(
    transactions: pd.DataFrame,
    *,
    horizon_days: int = 90,
    spacing_days: int = 120,
) -> TemporalSnapshots:
    minimum = pd.Timestamp(transactions["invoice_date"].min()).normalize()
    maximum = pd.Timestamp(transactions["invoice_date"].max()).normalize()
    test = maximum - pd.Timedelta(days=horizon_days)
    validation = test - pd.Timedelta(days=spacing_days)
    train = validation - pd.Timedelta(days=spacing_days)
    if train - minimum < pd.Timedelta(days=180):
        raise ValueError("At least 180 feature days plus three temporal label windows are required")
    return TemporalSnapshots(
        train=train, validation=validation, test=test, horizon_days=horizon_days
    )


def make_churn_dataset(
    transactions: pd.DataFrame,
    cutoff: str | pd.Timestamp | datetime,
    horizon_days: int = 90,
    minimum_history_days: int = 30,
) -> tuple[pd.DataFrame, pd.Series]:
    """Build as-of features and a future no-purchase label with explicit censoring."""

    cutoff = pd.Timestamp(cutoff)
    horizon_end = cutoff + pd.Timedelta(days=horizon_days)
    if horizon_end > transactions["invoice_date"].max():
        raise ValueError("Label horizon extends beyond available observations")
    pre = transactions[(transactions["invoice_date"] < cutoff) & ~transactions["is_return"]]
    if pre.empty:
        raise ValueError("No purchase history exists before the cutoff")
    post = transactions[
        (transactions["invoice_date"] >= cutoff)
        & (transactions["invoice_date"] < horizon_end)
        & ~transactions["is_return"]
    ]
    orders = pre.groupby(["customer_id", "invoice"], as_index=False).agg(
        order_date=("invoice_date", "min"), order_revenue=("net_revenue", "sum")
    )
    features = orders.groupby("customer_id", as_index=False).agg(
        last_order=("order_date", "max"),
        first_order=("order_date", "min"),
        frequency=("invoice", "nunique"),
        monetary=("order_revenue", "sum"),
        avg_order_value=("order_revenue", "mean"),
    )
    features["recency_days"] = (cutoff - features["last_order"]).dt.days
    features["tenure_days"] = (cutoff - features["first_order"]).dt.days
    for days in (90, 180):
        recent = pre[pre["invoice_date"] >= cutoff - pd.Timedelta(days=days)]
        counts = recent.groupby("customer_id")["invoice_date"].apply(lambda x: x.dt.date.nunique())
        features[f"purchase_days_{days}"] = features["customer_id"].map(counts).fillna(0)
    all_pre = transactions[transactions["invoice_date"] < cutoff]
    line_counts = all_pre.groupby("customer_id").size()
    return_counts = all_pre.groupby("customer_id")["is_return"].sum()
    features["return_rate"] = features["customer_id"].map(return_counts).fillna(0) / features[
        "customer_id"
    ].map(line_counts).clip(lower=1)
    features = features[features["tenure_days"] >= minimum_history_days].copy()
    active_after = set(post["customer_id"].unique())
    features["churned"] = (~features["customer_id"].isin(active_after)).astype(int)
    features = features.set_index("customer_id")
    return features[CHURN_FEATURES].astype(float), features["churned"]


def build_pipeline(seed: int = 42, features: list[str] | None = None) -> Pipeline:
    del features
    return Pipeline(
        [
            ("scaler", StandardScaler()),
            ("clf", LogisticRegression(max_iter=1_000, random_state=seed, class_weight=None)),
        ]
    )


def train_churn_model(X: pd.DataFrame, y: pd.Series, seed: int = 42) -> Pipeline:
    if y.nunique() < 2:
        raise ValueError("Churn training target must contain both classes")
    return build_pipeline(seed).fit(X, y)


def predict_churn_proba(model: Pipeline, X: pd.DataFrame) -> np.ndarray:
    return model.predict_proba(X)[:, 1]


def threshold_sweep(
    y_true: np.ndarray | pd.Series,
    proba: np.ndarray,
    cost_fp: float,
    cost_fn: float,
    capacity_fraction: float = 1.0,
) -> pd.DataFrame:
    y = np.asarray(y_true)
    probability = np.asarray(proba)
    rows = []
    for threshold in np.linspace(0.01, 1.00, 100):
        prediction = probability >= threshold
        tp = int(((prediction == 1) & (y == 1)).sum())
        fp = int(((prediction == 1) & (y == 0)).sum())
        fn = int(((prediction == 0) & (y == 1)).sum())
        contacted = int(prediction.sum())
        within_capacity = contacted <= int(np.ceil(len(y) * capacity_fraction))
        rows.append(
            {
                "threshold": float(threshold),
                "expected_cost": float(cost_fp * fp + cost_fn * fn),
                "precision": float(tp / contacted) if contacted else 0.0,
                "recall": float(tp / (tp + fn)) if tp + fn else 0.0,
                "contacted": contacted,
                "contact_fraction": contacted / len(y),
                "within_capacity": bool(within_capacity),
            }
        )
    return pd.DataFrame(rows)


def choose_threshold(sweep: pd.DataFrame) -> float:
    eligible = sweep[sweep["within_capacity"]]
    if eligible.empty:
        eligible = sweep
    best = eligible.sort_values(["expected_cost", "threshold"], ascending=[True, False]).iloc[0]
    return float(best["threshold"])


def decide(proba: np.ndarray, threshold: float) -> np.ndarray:
    return (np.asarray(proba) >= threshold).astype(int)
