"""Customer-level evaluation and uncertainty utilities."""

from __future__ import annotations

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    log_loss,
    roc_auc_score,
)


def expected_calibration_error(
    y_true: np.ndarray, probability: np.ndarray, bins: int = 10
) -> float:
    y = np.asarray(y_true)
    p = np.asarray(probability)
    edges = np.linspace(0, 1, bins + 1)
    total = len(y)
    error = 0.0
    for index in range(bins):
        mask = (p >= edges[index]) & (p < edges[index + 1] if index < bins - 1 else p <= 1)
        if mask.any():
            error += mask.mean() * abs(float(y[mask].mean()) - float(p[mask].mean()))
    return float(error if total else np.nan)


def calibration_curve_table(
    y_true: np.ndarray, probability: np.ndarray, bins: int = 10
) -> list[dict]:
    y = np.asarray(y_true)
    p = np.asarray(probability)
    bucket = np.minimum((p * bins).astype(int), bins - 1)
    rows = []
    for value in range(bins):
        mask = bucket == value
        if mask.any():
            rows.append(
                {
                    "bin": value,
                    "n": int(mask.sum()),
                    "mean_predicted": float(p[mask].mean()),
                    "observed_rate": float(y[mask].mean()),
                }
            )
    return rows


def binary_metrics(y_true: np.ndarray, probability: np.ndarray) -> dict[str, float | list[dict]]:
    y = np.asarray(y_true)
    p = np.asarray(probability)
    if np.unique(y).size < 2:
        raise ValueError("Evaluation target must contain both classes")
    clipped = np.clip(p, 1e-6, 1 - 1e-6)
    logits = np.log(clipped / (1 - clipped)).reshape(-1, 1)
    calibration = LogisticRegression(C=1e6, max_iter=1_000).fit(logits, y)
    return {
        "roc_auc": float(roc_auc_score(y, p)),
        "pr_auc": float(average_precision_score(y, p)),
        "brier_score": float(brier_score_loss(y, p)),
        "log_loss": float(log_loss(y, p, labels=[0, 1])),
        "ece_10": expected_calibration_error(y, p, bins=10),
        "prevalence": float(y.mean()),
        "calibration_intercept": float(calibration.intercept_[0]),
        "calibration_slope": float(calibration.coef_[0, 0]),
        "calibration_curve": calibration_curve_table(y, p, bins=10),
    }


def _metric_value(metric: str, y: np.ndarray, p: np.ndarray) -> float:
    if metric == "roc_auc":
        return float(roc_auc_score(y, p))
    if metric == "pr_auc":
        return float(average_precision_score(y, p))
    if metric == "brier_score":
        return float(brier_score_loss(y, p))
    raise ValueError(f"Unsupported bootstrap metric: {metric}")


def customer_bootstrap_interval(
    y_true: np.ndarray,
    probability: np.ndarray,
    *,
    metric: str = "roc_auc",
    n_boot: int = 1_000,
    confidence: float = 0.95,
    seed: int = 42,
) -> dict[str, float | int | str]:
    """Percentile interval resampling final-holdout customers, the observational unit."""

    y = np.asarray(y_true)
    p = np.asarray(probability)
    rng = np.random.default_rng(seed)
    estimates: list[float] = []
    for _ in range(n_boot):
        index = rng.integers(0, len(y), len(y))
        if np.unique(y[index]).size < 2:
            continue
        estimates.append(_metric_value(metric, y[index], p[index]))
    if len(estimates) < max(30, n_boot // 4):
        raise ValueError("Insufficient valid customer bootstrap samples")
    alpha = 1 - confidence
    return {
        "estimate": _metric_value(metric, y, p),
        "lower": float(np.quantile(estimates, alpha / 2)),
        "upper": float(np.quantile(estimates, 1 - alpha / 2)),
        "confidence": confidence,
        "sampling_unit": "customer",
        "valid_resamples": len(estimates),
    }


def paired_customer_bootstrap(
    y_true: np.ndarray,
    candidate: np.ndarray,
    baseline: np.ndarray,
    *,
    metric: str = "roc_auc",
    n_boot: int = 1_000,
    confidence: float = 0.95,
    seed: int = 42,
) -> dict[str, float | int | str]:
    y = np.asarray(y_true)
    candidate = np.asarray(candidate)
    baseline = np.asarray(baseline)
    if not (len(y) == len(candidate) == len(baseline)):
        raise ValueError("Paired predictions must have equal length")
    rng = np.random.default_rng(seed)
    differences: list[float] = []
    for _ in range(n_boot):
        index = rng.integers(0, len(y), len(y))
        if np.unique(y[index]).size < 2:
            continue
        differences.append(
            _metric_value(metric, y[index], candidate[index])
            - _metric_value(metric, y[index], baseline[index])
        )
    alpha = 1 - confidence
    observed = _metric_value(metric, y, candidate) - _metric_value(metric, y, baseline)
    return {
        "effect": observed,
        "lower": float(np.quantile(differences, alpha / 2)),
        "upper": float(np.quantile(differences, 1 - alpha / 2)),
        "confidence": confidence,
        "sampling_unit": "customer",
        "valid_resamples": len(differences),
    }


def paired_mean_bootstrap(
    candidate: np.ndarray,
    baseline: np.ndarray,
    *,
    n_boot: int = 1_000,
    confidence: float = 0.95,
    seed: int = 42,
) -> dict[str, float | int | str]:
    candidate = np.asarray(candidate, dtype=float)
    baseline = np.asarray(baseline, dtype=float)
    if len(candidate) != len(baseline) or not len(candidate):
        raise ValueError("Paired user metrics must be non-empty and equal length")
    differences = candidate - baseline
    rng = np.random.default_rng(seed)
    estimates = [
        float(rng.choice(differences, len(differences), replace=True).mean()) for _ in range(n_boot)
    ]
    alpha = 1 - confidence
    return {
        "effect": float(differences.mean()),
        "lower": float(np.quantile(estimates, alpha / 2)),
        "upper": float(np.quantile(estimates, 1 - alpha / 2)),
        "confidence": confidence,
        "sampling_unit": "eligible_customer",
        "valid_resamples": n_boot,
    }
