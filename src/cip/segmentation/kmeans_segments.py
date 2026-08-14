"""Evidence-led RFM clustering with gap uncertainty and stability checks."""

from __future__ import annotations

from collections.abc import Iterable

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score, silhouette_score
from sklearn.preprocessing import StandardScaler

RFM_COLUMNS = ["recency_days", "frequency", "monetary"]


def build_rfm(features: pd.DataFrame) -> pd.DataFrame:
    return features.set_index("customer_id")[RFM_COLUMNS].copy()


def prepare_matrix(rfm: pd.DataFrame, return_scaler: bool = False):
    transformed = rfm.copy()
    transformed["frequency"] = np.log1p(transformed["frequency"].clip(lower=0))
    transformed["monetary"] = np.sign(transformed["monetary"]) * np.log1p(
        transformed["monetary"].abs()
    )
    scaler = StandardScaler()
    matrix = scaler.fit_transform(transformed)
    return (matrix, scaler) if return_scaler else matrix


def _reference_log_inertias(X: np.ndarray, k: int, seed: int, n_ref: int) -> np.ndarray:
    rng = np.random.default_rng(seed + k * 10_007)
    minimum, maximum = X.min(axis=0), X.max(axis=0)
    values = []
    for _ in range(n_ref):
        reference = rng.uniform(minimum, maximum, size=X.shape)
        model = KMeans(n_clusters=k, random_state=int(rng.integers(0, 2**31 - 1)), n_init=10).fit(
            reference
        )
        values.append(np.log(max(model.inertia_, 1e-12)))
    return np.asarray(values)


def _stability(X: np.ndarray, k: int, seed: int, repeats: int = 12) -> tuple[float, float]:
    reference = KMeans(n_clusters=k, random_state=seed, n_init=20).fit(X).labels_
    values = []
    for offset in range(1, repeats + 1):
        labels = KMeans(n_clusters=k, random_state=seed + offset, n_init=10).fit(X).labels_
        values.append(adjusted_rand_score(reference, labels))
    return float(np.mean(values)), float(np.min(values))


def evaluate_k(
    X: np.ndarray,
    k_values: Iterable[int],
    seed: int = 42,
    n_ref: int = 20,
    stability_repeats: int = 12,
) -> pd.DataFrame:
    rows = []
    for k in k_values:
        if k < 2 or k >= len(X):
            continue
        model = KMeans(n_clusters=k, random_state=seed, n_init=20).fit(X)
        references = _reference_log_inertias(X, k, seed, n_ref)
        gap = float(references.mean() - np.log(max(model.inertia_, 1e-12)))
        gap_se = (
            float(references.std(ddof=1) * np.sqrt(1 + 1 / n_ref)) if n_ref > 1 else float("nan")
        )
        stability_mean, stability_min = _stability(X, k, seed, stability_repeats)
        counts = np.bincount(model.labels_)
        rows.append(
            {
                "k": int(k),
                "inertia": float(model.inertia_),
                "silhouette": float(silhouette_score(X, model.labels_)),
                "gap": gap,
                "gap_se": gap_se,
                "stability_mean_ari": stability_mean,
                "stability_min_ari": stability_min,
                "minimum_cluster_fraction": float(counts.min() / len(X)),
            }
        )
    if not rows:
        raise ValueError("No valid k values for the supplied matrix")
    scores = pd.DataFrame(rows).sort_values("k").reset_index(drop=True)
    scores["gap_one_se_selected"] = False
    gaps = scores["gap"].astype(float).to_numpy()
    gap_ses = scores["gap_se"].astype(float).to_numpy()
    for index in range(len(scores) - 1):
        if gaps[index] >= gaps[index + 1] - gap_ses[index + 1]:
            scores.loc[index, "gap_one_se_selected"] = True
            break
    if not scores["gap_one_se_selected"].any():
        scores.loc[scores["gap"].idxmax(), "gap_one_se_selected"] = True
    return scores


def recommend_k(
    scores: pd.DataFrame,
    minimum_stability: float = 0.80,
    minimum_cluster_fraction: float = 0.03,
) -> int:
    eligible = scores[
        (scores["stability_mean_ari"] >= minimum_stability)
        & (scores["minimum_cluster_fraction"] >= minimum_cluster_fraction)
    ]
    if eligible.empty:
        eligible = scores
    gap_choice = eligible[eligible["gap_one_se_selected"]]
    if not gap_choice.empty:
        return int(gap_choice.sort_values(["k"]).iloc[0]["k"])
    return int(eligible["k"].to_numpy()[int(eligible["silhouette"].to_numpy().argmax())])


def fit_segments(X: np.ndarray, k: int, seed: int = 42):
    model = KMeans(n_clusters=k, random_state=seed, n_init=20).fit(X)
    return model, model.labels_


def _rule_label(row: pd.Series, medians: pd.Series) -> tuple[str, str]:
    recent = row["recency_days"] <= medians["recency_days"]
    frequent = row["frequency"] >= medians["frequency"]
    valuable = row["monetary"] >= medians["monetary"]
    if recent and frequent and valuable:
        label = "Recent / frequent / high value"
    elif not recent and valuable:
        label = "Lapsed / high historical value"
    elif recent and not frequent:
        label = "Recent / occasional"
    elif frequent:
        label = "Frequent / lower value"
    else:
        label = "Lapsed / occasional"
    rule = f"recency {'≤' if recent else '>'} median; frequency {'≥' if frequent else '<'} median; monetary {'≥' if valuable else '<'} median"
    return label, rule


def segment_profile(rfm: pd.DataFrame, labels: np.ndarray) -> pd.DataFrame:
    data = rfm.copy()
    data["segment"] = labels
    profile = (
        data.groupby("segment")
        .agg(
            size=("recency_days", "size"),
            recency_days=("recency_days", "mean"),
            frequency=("frequency", "mean"),
            monetary=("monetary", "mean"),
        )
        .reset_index()
    )
    profile["neutral_label"] = profile["segment"].map(lambda value: f"Cluster {int(value)}")
    medians = profile[RFM_COLUMNS].median()
    labelled = profile.apply(lambda row: _rule_label(row, medians), axis=1)
    profile["display_label"] = [value[0] for value in labelled]
    profile["label_rule"] = [value[1] for value in labelled]
    profile["label"] = profile[
        "neutral_label"
    ]  # compatibility; business actions use evidence columns
    return profile.sort_values("segment").reset_index(drop=True)
