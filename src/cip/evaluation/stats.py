import numpy as np
from scipy import stats
from sklearn.model_selection import StratifiedKFold, cross_val_score


def cross_val_scores(estimator, X, y, cv: int = 5,
                     scoring: str = "roc_auc", seed: int = 42) -> np.ndarray:
    skf = StratifiedKFold(n_splits=cv, shuffle=True, random_state=seed)
    return cross_val_score(estimator, X, y, cv=skf, scoring=scoring)


def compare_models(baseline_scores, candidate_scores, alpha: float = 0.05) -> dict:
    baseline_scores = np.asarray(baseline_scores)
    candidate_scores = np.asarray(candidate_scores)
    t_stat, p_value = stats.ttest_rel(candidate_scores, baseline_scores)
    return {
        "mean_baseline": float(baseline_scores.mean()),
        "mean_candidate": float(candidate_scores.mean()),
        "mean_diff": float(candidate_scores.mean() - baseline_scores.mean()),
        "t_stat": float(t_stat),
        "p_value": float(p_value),
        "significant": bool(p_value < alpha),
    }


def bootstrap_ci(data, n_boot: int = 2000, ci: float = 0.95,
                 seed: int = 42) -> tuple[float, float]:
    data = np.asarray(data)
    rng = np.random.default_rng(seed)
    means = np.array([rng.choice(data, size=len(data), replace=True).mean()
                      for _ in range(n_boot)])
    lo = float(np.percentile(means, (1 - ci) / 2 * 100))
    hi = float(np.percentile(means, (1 + ci) / 2 * 100))
    return lo, hi
