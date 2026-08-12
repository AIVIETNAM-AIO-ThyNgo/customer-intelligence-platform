import numpy as np

from cip.evaluation.stats import (
    binary_metrics,
    customer_bootstrap_interval,
    paired_customer_bootstrap,
)


def test_final_holdout_metrics_include_discrimination_and_calibration():
    y = np.array([0, 0, 0, 1, 1, 1] * 20)
    p = np.tile([0.1, 0.2, 0.4, 0.6, 0.8, 0.9], 20)
    metrics = binary_metrics(y, p)
    assert {"roc_auc", "pr_auc", "brier_score", "log_loss", "ece_10"} <= metrics.keys()


def test_bootstrap_resamples_customers_and_brackets_effect():
    y = np.array([0, 1] * 80)
    candidate = np.where(y, 0.8, 0.2)
    baseline = np.repeat(0.5, len(y))
    interval = customer_bootstrap_interval(y, candidate, n_boot=100, seed=1)
    effect = paired_customer_bootstrap(y, candidate, baseline, n_boot=100, seed=1)
    assert interval["sampling_unit"] == "customer"
    assert interval["lower"] <= interval["estimate"] <= interval["upper"]
    assert effect["lower"] > 0
    assert "t_stat" not in effect and "p_value" not in effect
