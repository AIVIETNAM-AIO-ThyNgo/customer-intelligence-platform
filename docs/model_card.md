# Churn-Risk Model Card

- **Intended use:** prioritize a capacity-limited list for human review or a randomized retention experiment.
- **Prohibited use:** automatic denial, pricing, causal uplift claims, or guaranteed retention impact.
- **Target:** no purchase during 90 days after an as-of date among customers with at least 30 days of history.
- **Temporal roles:** earliest snapshot trains; later validation calibrates and locks policy; latest snapshot tests once.
- **Features:** recency, frequency, net monetary value, average order value, tenure, return rate, and recent purchase-day counts.
- **Calibration:** Platt scaling on validation predictions only.
- **Baselines:** prevalence and recency-only logistic regression.
- **Real-data performance:** ROC-AUC 0.771 (95% CI 0.758–0.783), PR-AUC 0.780, Brier 0.195, ECE 0.072.
- **Known limitation:** AUC lift over recency-only is inconclusive. The source is historical single-retailer data and no intervention labels exist.
- **Monitoring:** feature PSI, prevalence, calibration, contact volume and realized outcomes by time and customer group.
