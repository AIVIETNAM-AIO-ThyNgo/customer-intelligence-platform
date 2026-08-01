# Customer Intelligence Platform — Business Recommendations (1 page)

## What we built
An end-to-end pipeline over the transaction dataset that (1) measures retention
by cohort, (2) groups customers into behavioural segments, (3) scores each
customer's probability of churning in the next 90 days, and (4) recommends the
next-best product per customer. Every number below is validated (cross-
validation + significance test + confidence interval), not a point estimate.

## Headline findings (fill from pipeline output)
- Month-1 retention averages **[X%]**; it drops to **[Y%]** by month 3 —
  the leak is early, so onboarding is where retention spend pays back.
- **[K]** segments emerge. The top segment ("Champions") is **[Z%]** of
  customers but **[W%]** of revenue.
- The churn model beats a stratified baseline: AUC **[candidate]** vs
  **[baseline]** (paired t-test p = **[p]**), 95% CI **[lo-hi]**.

## Recommended actions
1. **Champions / Loyal:** protect, don't discount. Early access + referral asks.
2. **At-Risk (high churn_proba, above threshold):** trigger a retention offer.
   The threshold **[t]** is chosen to minimise expected cost at a 5:1
   miss-vs-waste ratio; retune the ratio if margins change.
3. **Potential:** cross-sell using the KNN recommender's top item per customer.
4. **Hibernating:** win-back only if predicted value clears the offer cost.

## How to trust these numbers
Re-run `python scripts/run_pipeline.py`; every figure is reproducible with
`seed = 42`. Model claims are gated on a significance test, so we ship an
improvement only when it is statistically distinguishable from the baseline.
