import json
from pathlib import Path

import pandas as pd
import streamlit as st

from cip.config import PROCESSED_DIR
from cip.data.loader import load_transactions
from cip.action.recommender import build_user_item, fit_item_neighbors, recommend


def _load_artifacts():
    cohort = pd.read_parquet(PROCESSED_DIR / "cohort_retention.parquet")
    feats = pd.read_parquet(PROCESSED_DIR / "customer_features.parquet")
    profile = pd.read_parquet(PROCESSED_DIR / "segment_profile.parquet")
    evaluation = json.loads((PROCESSED_DIR / "evaluation.json").read_text())
    return cohort, feats, profile, evaluation


def main():
    st.set_page_config(page_title="Customer Intelligence Platform", layout="wide")
    st.title("Customer Intelligence Platform")

    if not (PROCESSED_DIR / "evaluation.json").exists():
        st.warning("No artifacts found. Run `python scripts/run_pipeline.py` first.")
        return

    cohort, feats, profile, evaluation = _load_artifacts()

    st.header("1. Retention (cohort analysis)")
    heat = cohort.pivot(index="cohort_month", columns="months_since",
                        values="retention_rate")
    st.dataframe(heat.style.format("{:.0%}"))

    st.header("2. Segments")
    st.dataframe(profile)
    st.bar_chart(profile.set_index("label")["size"])

    st.header("3. Churn scoring")
    st.metric("Cost-optimal decision threshold", f"{evaluation['threshold']:.2f}")
    st.bar_chart(feats["churn_proba"].dropna())
    flagged = int((feats["decision"] == 1).sum())
    st.write(f"Customers flagged for retention action: **{flagged}** of {len(feats)}")

    st.header("4. Next-best-item recommender")
    tx = load_transactions()
    data = build_user_item(tx)
    model = fit_item_neighbors(data, metric="cosine", n_neighbors=20)
    cid = st.selectbox("Customer", data.customer_ids)
    if st.button("Recommend"):
        st.write(recommend(data, model, cid, n=5))

    st.header("5. Evaluation gate")
    comp = evaluation["model_comparison"]
    st.write(f"Candidate AUC {comp['mean_candidate']:.3f} vs baseline "
             f"{comp['mean_baseline']:.3f} "
             f"(p = {comp['p_value']:.4f}, "
             f"significant = {comp['significant']})")
    lo, hi = evaluation["auc_ci"]
    st.write(f"95% bootstrap CI for candidate AUC: [{lo:.3f}, {hi:.3f}]")
    st.caption("See docs/business_recommendations.md for the action plan.")


if __name__ == "__main__":
    main()
