import numpy as np
from cip.segmentation.kmeans_segments import (
    RFM_COLUMNS, build_rfm, prepare_matrix, evaluate_k, recommend_k,
    fit_segments, segment_profile,
)


def test_build_rfm_shape(features):
    rfm = build_rfm(features)
    assert list(rfm.columns) == RFM_COLUMNS
    assert rfm.index.name == "customer_id"


def test_evaluate_k_reports_every_k(features):
    X = prepare_matrix(build_rfm(features))
    scores = evaluate_k(X, k_values=range(2, 5), seed=42, n_ref=3)
    assert set(scores["k"]) == {2, 3, 4}
    assert scores["silhouette"].notna().all()


def test_recommend_k_in_range(features):
    X = prepare_matrix(build_rfm(features))
    scores = evaluate_k(X, k_values=range(2, 5), seed=42, n_ref=3)
    assert recommend_k(scores) in {2, 3, 4}


def test_fit_and_profile(features):
    rfm = build_rfm(features)
    X = prepare_matrix(rfm)
    model, labels = fit_segments(X, k=3, seed=42)
    assert len(np.unique(labels)) == 3
    prof = segment_profile(rfm, labels)
    assert len(prof) == 3
    assert "label" in prof.columns
    assert prof["size"].sum() == len(rfm)
