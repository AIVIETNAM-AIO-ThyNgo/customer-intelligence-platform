"""Small, dependency-free deployment monitoring utilities."""

from __future__ import annotations

import numpy as np
import pandas as pd


def population_stability_index(reference: pd.Series, current: pd.Series, bins: int = 10) -> float:
    reference_values = pd.to_numeric(reference, errors="coerce").dropna().to_numpy()
    current_values = pd.to_numeric(current, errors="coerce").dropna().to_numpy()
    if not len(reference_values) or not len(current_values):
        raise ValueError("PSI requires non-empty numeric reference and current samples")
    edges = np.unique(np.quantile(reference_values, np.linspace(0, 1, bins + 1)))
    if len(edges) < 3:
        return 0.0 if np.allclose(reference_values.mean(), current_values.mean()) else float("inf")
    edges[0], edges[-1] = -np.inf, np.inf
    expected = np.histogram(reference_values, bins=edges)[0] / len(reference_values)
    actual = np.histogram(current_values, bins=edges)[0] / len(current_values)
    expected = np.clip(expected, 1e-6, None)
    actual = np.clip(actual, 1e-6, None)
    return float(np.sum((actual - expected) * np.log(actual / expected)))


def drift_report(reference: pd.DataFrame, current: pd.DataFrame, columns: list[str]) -> dict:
    return {
        column: {
            "psi": population_stability_index(reference[column], current[column]),
            "status": "review"
            if population_stability_index(reference[column], current[column]) >= 0.20
            else "within_tolerance",
        }
        for column in columns
    }
