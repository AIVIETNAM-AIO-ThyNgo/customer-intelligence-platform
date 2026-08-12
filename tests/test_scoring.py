import numpy as np
import pytest

from cip.scoring.churn_model import (
    PlattCalibrator,
    choose_temporal_snapshots,
    choose_threshold,
    make_churn_dataset,
    threshold_sweep,
    train_churn_model,
)


def test_temporal_snapshots_and_feature_label_boundaries(transactions):
    snapshots = choose_temporal_snapshots(transactions, horizon_days=90, spacing_days=120)
    assert snapshots.train < snapshots.validation < snapshots.test
    assert snapshots.validation - snapshots.train >= np.timedelta64(90, "D")
    X, y = make_churn_dataset(transactions, snapshots.test, horizon_days=90)
    assert len(X) == len(y) and y.nunique() == 2
    assert set(X.index) == set(y.index)


def test_horizon_censoring_is_rejected(transactions):
    with pytest.raises(ValueError, match="extends beyond"):
        make_churn_dataset(transactions, transactions["invoice_date"].max(), horizon_days=90)


def test_calibration_and_threshold_use_separate_inputs(transactions):
    snapshots = choose_temporal_snapshots(transactions)
    X_train, y_train = make_churn_dataset(transactions, snapshots.train)
    X_val, y_val = make_churn_dataset(transactions, snapshots.validation)
    model = train_churn_model(X_train, y_train)
    raw = model.predict_proba(X_val)[:, 1]
    calibrated = PlattCalibrator().fit(raw, y_val).predict(raw)
    assert np.all((calibrated >= 0) & (calibrated <= 1))
    sweep = threshold_sweep(y_val, calibrated, 1, 5, capacity_fraction=0.2)
    threshold = choose_threshold(sweep)
    selected = sweep[np.isclose(sweep["threshold"], threshold)].iloc[0]
    assert bool(selected["within_capacity"])
