# Customer Intelligence Platform

End-to-end customer analytics on one e-commerce transaction dataset:
cohort/LTV SQL, K-Means segmentation, churn scoring with a cost-based decision
threshold, a KNN recommender, and a statistically validated evaluation layer,
surfaced in a Streamlit dashboard.

## Quickstart
    make setup            # editable install + dev deps
    make test             # run the full pytest suite
    make pipeline         # writes artifacts to data/processed/
    make dashboard        # launch the Streamlit dashboard

## Real data (optional)
Runs on synthetic data out of the box. To use the real dataset, download the
UCI **Online Retail II** CSV, save it as `data/raw/online_retail_II.csv`, and
re-run `make pipeline` — the loader swaps it in automatically.

## Layers (teammate ownership)
1. Data + SQL — `src/cip/data`, `src/cip/sql_layer`, `sql/`
2. Segmentation — `src/cip/segmentation`
3. Scoring — `src/cip/scoring`
4. Action / recommender — `src/cip/action`
5. Evaluation — `src/cip/evaluation`
Integration — `src/cip/pipeline.py`, `app/dashboard.py`, `docs/`
