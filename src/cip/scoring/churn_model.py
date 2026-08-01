import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

CHURN_FEATURES = ["recency_days", "frequency", "monetary",
                  "avg_order_value", "tenure_days"]


def make_churn_dataset(transactions: pd.DataFrame, cutoff,
                       horizon_days: int = 90):
    """Temporal split: features from pre-cutoff behaviour predict whether the
    customer buys again within `horizon_days` after cutoff. Avoids label leakage.
    """
    cutoff = pd.Timestamp(cutoff)
    horizon_end = cutoff + pd.Timedelta(days=horizon_days)
    pre = transactions[transactions["invoice_date"] < cutoff]
    post = transactions[(transactions["invoice_date"] >= cutoff)
                        & (transactions["invoice_date"] < horizon_end)]

    orders = (pre.groupby(["customer_id", "invoice"])
                 .agg(order_date=("invoice_date", "min"),
                      order_revenue=("line_revenue", "sum"))
                 .reset_index())
    feat = (orders.groupby("customer_id")
                  .agg(last_order=("order_date", "max"),
                       first_order=("order_date", "min"),
                       frequency=("invoice", "nunique"),
                       monetary=("order_revenue", "sum"),
                       avg_order_value=("order_revenue", "mean"))
                  .reset_index())
    feat["recency_days"] = (cutoff - feat["last_order"]).dt.days.astype(int)
    feat["tenure_days"] = (cutoff - feat["first_order"]).dt.days.astype(int)

    active_after = set(post["customer_id"].unique())
    feat["churned"] = (~feat["customer_id"].isin(active_after)).astype(int)

    feat = feat.set_index("customer_id")
    return feat[CHURN_FEATURES], feat["churned"]


def build_pipeline(seed: int = 42) -> Pipeline:
    return Pipeline([
        ("scaler", StandardScaler()),
        ("clf", LogisticRegression(max_iter=1000, random_state=seed)),
    ])


def train_churn_model(X: pd.DataFrame, y: pd.Series, seed: int = 42) -> Pipeline:
    return build_pipeline(seed).fit(X, y)


def predict_churn_proba(model: Pipeline, X: pd.DataFrame) -> np.ndarray:
    return model.predict_proba(X)[:, 1]


def threshold_sweep(y_true, proba, cost_fp: float, cost_fn: float) -> pd.DataFrame:
    y_true = np.asarray(y_true)
    proba = np.asarray(proba)
    rows = []
    for t in np.linspace(0.05, 0.95, 19):
        pred = (proba >= t).astype(int)
        tp = int(((pred == 1) & (y_true == 1)).sum())
        fp = int(((pred == 1) & (y_true == 0)).sum())
        fn = int(((pred == 0) & (y_true == 1)).sum())
        precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        rows.append({"threshold": round(float(t), 3),
                     "expected_cost": float(cost_fp * fp + cost_fn * fn),
                     "precision": float(precision),
                     "recall": float(recall)})
    return pd.DataFrame(rows)


def choose_threshold(sweep: pd.DataFrame) -> float:
    return float(sweep.loc[sweep["expected_cost"].idxmin(), "threshold"])


def decide(proba, threshold: float) -> np.ndarray:
    return (np.asarray(proba) >= threshold).astype(int)
