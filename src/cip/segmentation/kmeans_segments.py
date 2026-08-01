from typing import Iterable

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

RFM_COLUMNS = ["recency_days", "frequency", "monetary"]
_SEGMENT_NAMES = ["Champions", "Loyal", "Potential", "At-Risk",
                  "Hibernating", "Low-Value"]


def build_rfm(features: pd.DataFrame) -> pd.DataFrame:
    return features.set_index("customer_id")[RFM_COLUMNS].copy()


def prepare_matrix(rfm: pd.DataFrame) -> np.ndarray:
    X = rfm.copy()
    X["frequency"] = np.log1p(X["frequency"].clip(lower=0))
    X["monetary"] = np.log1p(X["monetary"].clip(lower=0))
    return StandardScaler().fit_transform(X.values)


def _reference_log_inertia(X: np.ndarray, k: int, seed: int, n_ref: int) -> float:
    rng = np.random.default_rng(seed)
    mins, maxs = X.min(axis=0), X.max(axis=0)
    logs = []
    for _ in range(n_ref):
        ref = rng.uniform(mins, maxs, size=X.shape)
        km = KMeans(n_clusters=k, random_state=seed, n_init=10).fit(ref)
        logs.append(np.log(max(km.inertia_, 1e-12)))
    return float(np.mean(logs))


def evaluate_k(X: np.ndarray, k_values: Iterable[int],
               seed: int = 42, n_ref: int = 5) -> pd.DataFrame:
    rows = []
    for k in k_values:
        km = KMeans(n_clusters=k, random_state=seed, n_init=10).fit(X)
        sil = float(silhouette_score(X, km.labels_)) if k > 1 else float("nan")
        gap = _reference_log_inertia(X, k, seed, n_ref) - np.log(max(km.inertia_, 1e-12))
        rows.append({"k": int(k), "inertia": float(km.inertia_),
                     "silhouette": sil, "gap": float(gap)})
    return pd.DataFrame(rows)


def recommend_k(scores: pd.DataFrame) -> int:
    valid = scores.dropna(subset=["silhouette"])
    return int(valid.loc[valid["silhouette"].idxmax(), "k"])


def fit_segments(X: np.ndarray, k: int, seed: int = 42):
    km = KMeans(n_clusters=k, random_state=seed, n_init=10).fit(X)
    return km, km.labels_


def segment_profile(rfm: pd.DataFrame, labels: np.ndarray) -> pd.DataFrame:
    df = rfm.copy()
    df["segment"] = labels
    prof = df.groupby("segment").agg(
        size=("recency_days", "size"),
        recency_days=("recency_days", "mean"),
        frequency=("frequency", "mean"),
        monetary=("monetary", "mean"),
    ).reset_index()
    ranked = prof.sort_values("monetary", ascending=False).reset_index(drop=True)
    ranked["label"] = [
        _SEGMENT_NAMES[i] if i < len(_SEGMENT_NAMES) else f"Segment {i}"
        for i in range(len(ranked))
    ]
    return ranked.sort_values("segment").reset_index(drop=True)
