import pytest

from cip.action.recommender import (
    build_user_item,
    evaluate_recommender,
    fit_item_neighbors,
    recommend,
    temporal_last_basket_split,
)


def test_temporal_last_basket_never_appears_in_training(transactions):
    split = temporal_last_basket_split(transactions)
    for customer_id in split.eligible_customers[:25]:
        assert (
            split.train.loc[split.train["customer_id"] == customer_id, "invoice_date"].max()
            < split.cutoff_by_customer[customer_id]
        )


def test_recommendations_have_descriptions_explanations_and_valid_scores(transactions):
    split = temporal_last_basket_split(transactions)
    data = build_user_item(split.train)
    similarity = fit_item_neighbors(data)
    items = recommend(data, similarity, split.eligible_customers[0], n=5)
    assert items and len(items) <= 5
    assert all(item.description and item.explanation and item.score >= 0 for item in items)
    with pytest.raises(ValueError, match="Only cosine"):
        fit_item_neighbors(data, metric="euclidean")


def test_recommender_reports_paired_temporal_baseline_evidence(transactions):
    report, users, _ = evaluate_recommender(
        temporal_last_basket_split(transactions),
        k=5,
        n_boot=50,
        seed=3,
    )
    assert len(users) == report["eligible_customers"]
    assert {"recall", "ndcg", "map"} <= report["candidate"].keys()
    assert report["paired_effects"]["ndcg"]["sampling_unit"] == "eligible_customer"
    assert "catalogue_coverage" in report and "latency_ms" in report
