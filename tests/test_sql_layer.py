from cip.sql_layer.analytics import cohort_retention, customer_features, customer_order_ltv


def test_customer_features_columns(features):
    expected = {"customer_id", "recency_days", "frequency", "monetary",
                "avg_order_value", "tenure_days"}
    assert expected.issubset(set(features.columns))
    assert (features["recency_days"] >= 0).all()
    assert (features["frequency"] >= 1).all()


def test_cohort_month_zero_is_full_retention(con):
    coh = cohort_retention(con)
    m0 = coh[coh["months_since"] == 0]
    assert (m0["retention_rate"] > 0.999).all()


def test_ltv_cumulative_is_monotonic(con):
    ltv = customer_order_ltv(con)
    sample = ltv[ltv["customer_id"] == ltv["customer_id"].iloc[0]].sort_values("order_seq")
    diffs = sample["cumulative_revenue"].diff().dropna()
    assert (diffs >= -1e-9).all()
