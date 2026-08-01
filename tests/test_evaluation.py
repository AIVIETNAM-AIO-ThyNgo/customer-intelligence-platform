import numpy as np
from cip.evaluation.stats import cross_val_scores, compare_models, bootstrap_ci


def test_cross_val_scores_length():
    from sklearn.linear_model import LogisticRegression
    from sklearn.datasets import make_classification
    X, y = make_classification(n_samples=200, random_state=0)
    scores = cross_val_scores(LogisticRegression(max_iter=500), X, y, cv=4)
    assert len(scores) == 4
    assert (scores >= 0).all() and (scores <= 1).all()


def test_compare_models_detects_difference():
    baseline = np.array([0.50, 0.51, 0.49, 0.50, 0.52])
    candidate = np.array([0.70, 0.72, 0.68, 0.71, 0.69])
    result = compare_models(baseline, candidate, alpha=0.05)
    assert result["mean_diff"] > 0
    assert result["significant"] is True
    assert "p_value" in result


def test_bootstrap_ci_brackets_mean():
    data = np.array([0.70, 0.72, 0.68, 0.71, 0.69])
    lo, hi = bootstrap_ci(data, n_boot=1000, ci=0.95, seed=42)
    assert lo <= data.mean() <= hi
    assert lo <= hi
