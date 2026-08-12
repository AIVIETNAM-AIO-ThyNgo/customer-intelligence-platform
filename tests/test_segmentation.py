from cip.segmentation.kmeans_segments import (
    build_rfm,
    evaluate_k,
    fit_segments,
    prepare_matrix,
    recommend_k,
    segment_profile,
)


def test_gap_uncertainty_stability_and_minimum_size_are_reported(features):
    matrix = prepare_matrix(build_rfm(features))
    scores = evaluate_k(matrix, range(2, 5), n_ref=5, stability_repeats=4)
    assert {
        "gap_se",
        "gap_one_se_selected",
        "stability_mean_ari",
        "minimum_cluster_fraction",
    } <= set(scores)
    assert recommend_k(scores) in {2, 3, 4}


def test_cluster_identifiers_are_neutral_and_labels_are_rule_traceable(features):
    rfm = build_rfm(features)
    matrix = prepare_matrix(rfm)
    _, labels = fit_segments(matrix, 3)
    profile = segment_profile(rfm, labels)
    assert profile["neutral_label"].str.match(r"Cluster \d+").all()
    assert profile["label"].equals(profile["neutral_label"])
    assert profile["label_rule"].str.contains("recency").all()
