import numpy as np
import pandas as pd
from cip.scoring.churn_model import (
    CHURN_FEATURES, make_churn_dataset, build_pipeline, train_churn_model,
    predict_churn_proba, threshold_sweep, choose_threshold, decide,
)


def _cutoff(transactions):
    return transactions["invoice_date"].max() - pd.Timedelta(days=120)


def test_make_churn_dataset_is_binary(transactions):
    X, y = make_churn_dataset(transactions, cutoff=_cutoff(transactions), horizon_days=90)
    assert list(X.columns) == CHURN_FEATURES
    assert set(y.unique()).issubset({0, 1})
    assert len(set(y.unique())) == 2


def test_proba_in_unit_interval(transactions):
    X, y = make_churn_dataset(transactions, cutoff=_cutoff(transactions))
    model = train_churn_model(X, y)
    proba = predict_churn_proba(model, X)
    assert proba.shape[0] == len(X)
    assert (proba >= 0).all() and (proba <= 1).all()


def test_threshold_and_decision(transactions):
    X, y = make_churn_dataset(transactions, cutoff=_cutoff(transactions))
    model = train_churn_model(X, y)
    proba = predict_churn_proba(model, X)
    sweep = threshold_sweep(y.values, proba, cost_fp=1.0, cost_fn=5.0)
    assert {"threshold", "expected_cost", "precision", "recall"}.issubset(sweep.columns)
    t = choose_threshold(sweep)
    assert 0.0 < t < 1.0
    d = decide(proba, t)
    assert set(np.unique(d)).issubset({0, 1})


def test_build_pipeline_is_unfitted():
    pipe = build_pipeline()
    assert pipe.steps[-1][0] == "clf"
