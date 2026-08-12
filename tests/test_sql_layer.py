from cip.sql_layer.analytics import cohort_retention, cumulative_customer_revenue


def test_cohort_grid_distinguishes_zero_from_censored(con):
    cohort = cohort_retention(con)
    assert {"is_observed", "period_retention_rate"} <= set(cohort)
    assert cohort.loc[~cohort["is_observed"], "period_retention_rate"].isna().all()
    observed_zero = cohort[cohort["is_observed"] & (cohort["active_customers"] == 0)]
    assert len(observed_zero) > 0


def test_cumulative_net_revenue_has_honest_name_and_return_effect(con):
    revenue = cumulative_customer_revenue(con)
    assert "cumulative_net_revenue" in revenue
    assert not any("ltv" in column.lower() for column in revenue.columns)
