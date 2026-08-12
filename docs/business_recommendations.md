# Decision Brief — Online Retail II Customer Evidence

## What the evidence supports

The locked temporal test contains 5,179 eligible churn records. The calibrated model’s ROC-AUC is **0.771** (customer-bootstrap 95% CI **0.758–0.783**) and PR-AUC is **0.780** at 56.9% prevalence. Its AUC improvement over a recency-only model is **0.0045** (95% CI **−0.0040 to 0.0140**), so complexity beyond recency is not justified by discrimination alone. Calibration is imperfect (Brier **0.195**, ECE **0.072**) and probabilities should be monitored before operational use.

The temporal next-basket recommender achieves NDCG@5 **0.120** versus popularity **0.075** on the same 4,255 eligible customers. Its paired lift is **0.0449** (95% CI **0.0388–0.0514**). This supports an offline ranking claim, not a revenue or conversion claim.

Three descriptive clusters were selected using gap, stability and minimum-size evidence. They are retained as neutral cluster IDs. No action is assigned from a marketing name alone.

## Recommended decisions

1. **Use churn scores as a constrained review queue, not an automatic retention treatment.** Start with the configured capacity ceiling and show the assumed offer and missed-opportunity costs. Before scaling, randomize eligible customers between intervention and control to estimate incremental retention, margin and adverse discounting effects.
2. **Pilot the recommender with guardrails.** Display descriptions and explanations, label popularity fallbacks, suppress unavailable items, and A/B test customer-level conversion and gross margin. Offline ranking lift is promising but does not establish business impact.
3. **Use cohort and cluster outputs diagnostically.** Compare only cohorts with adequate follow-up; distinguish observed zero from censoring. Review cluster profiles with domain owners and attach actions only through explicit, approved rules.
4. **Monitor before trusting.** Track feature PSI, calibration, outcome prevalence, contact capacity, ranking coverage, latency, returns and fallback frequency by run and time period.

## Assumptions and limits

The dataset is one UK retailer from 2009–2011. Customer identifiers are pseudonymised in published artifacts. Return lines are retained as signed revenue but are not fully linked to original purchases. The policy costs are illustrative and no causal treatment evidence exists. Every value above maps to `docs/claims.json` and run `c406cbf65eb53179`.
