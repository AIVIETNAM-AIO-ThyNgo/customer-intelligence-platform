"""Streamlit dashboard.

Reads only versioned, locked artifacts via ``cip.artifacts.load_bundle`` (FR-023):
it never loads raw transactions and never fits models at interaction time. Every
decision-support output carries run identity, uncertainty, limitations, and the
non-causal warning (FR-024).
"""

from pathlib import Path

import streamlit as st

from cip.artifacts import ArtifactCompatibilityError, load_bundle
from cip.config import PROCESSED_DIR


def _safe_load(directory: Path):
    try:
        return load_bundle(directory), None
    except (FileNotFoundError, ArtifactCompatibilityError, KeyError) as exc:
        return None, str(exc)


def _provenance_banner(manifest: dict) -> None:
    if manifest.get("is_simulation", True):
        st.error(
            "SIMULATION DATA — smoke-test output only. These numbers are NOT "
            "evidence of real customer behaviour."
        )
    else:
        st.success("Real dataset (UCI Online Retail II).")
    st.caption(
        f"run_id `{manifest.get('run_id', '?')}` · source `{manifest.get('data_source', '?')}` · "
        f"rows {manifest.get('row_count', '?')} · "
        f"artifact schema {manifest.get('artifact_schema_version', '?')} · "
        f"code {manifest.get('code_version', '?')}"
    )


def main() -> None:
    st.set_page_config(page_title="Customer Intelligence Platform", layout="wide")
    st.title("Customer Intelligence Platform")

    bundle, error = _safe_load(PROCESSED_DIR)
    if error is not None:
        st.warning(
            "Artifacts unavailable or incompatible: "
            f"{error}\n\nRun `python scripts/run_pipeline.py --data-source uci "
            "--input-path data/raw/online_retail_II.xlsx` (or `--data-source synthetic` "
            "for a labelled smoke test) to (re)build the bundle."
        )
        return

    manifest = bundle["manifest"]
    evaluation = bundle["evaluation"]
    _provenance_banner(manifest)

    st.header("1. Retention (cohort analysis)")
    cohort = bundle["cohorts"]
    st.caption(evaluation.get("retention_definition", ""))
    if {"cohort_month", "months_since", "retention_rate"}.issubset(cohort.columns):
        heat = cohort.pivot(index="cohort_month", columns="months_since", values="retention_rate")
        st.dataframe(heat.style.format("{:.0%}", na_rep="—"))
        st.caption("Blank cells (—) are censored/unavailable follow-up, not zero retention.")
    else:
        st.dataframe(cohort)

    st.header("2. Segments")
    seg = evaluation.get("segmentation", {})
    st.caption(
        f"k = {seg.get('selected_k', evaluation.get('chosen_k', '?'))} · "
        f"selection: {seg.get('selection_rule', 'see evaluation')}"
    )
    st.dataframe(bundle["segments"])
    st.caption(
        "Cluster IDs are neutral. Rule-based labels appear only when segmentation "
        "is stable (mean ARI ≥ 0.75); otherwise IDs stay neutral."
    )

    st.header("3. Churn scoring")
    churn = evaluation.get("churn", {})
    policy = churn.get("locked_policy", {})
    st.metric(
        "Decision threshold (selected on validation)",
        f"{policy.get('threshold', float('nan')):.2f}",
    )
    st.caption(f"Estimand: {churn.get('estimand', '')}")
    candidate = churn.get("candidate", {})
    interval = churn.get("roc_auc_interval", {})
    if candidate:
        st.write(
            f"Test ROC-AUC **{candidate.get('roc_auc', float('nan')):.3f}** "
            f"(95% CI [{interval.get('lower', float('nan')):.3f}, "
            f"{interval.get('upper', float('nan')):.3f}], resampled over customers)."
        )
    feats = bundle["customers"]
    if "decision" in feats.columns:
        flagged = int((feats["decision"] == 1).sum())
        st.write(f"Customers flagged for prioritised outreach: **{flagged}** of {len(feats)}")
    if policy.get("warning"):
        st.warning(policy["warning"])

    st.header("4. Next-best-item recommender")
    recs = bundle["recommendations"]
    rec_report = evaluation.get("recommendation", {})
    st.caption(
        f"Leave-last-basket-out eval @K={rec_report.get('k', 10)} · "
        f"cold-start: {rec_report.get('cold_start_policy', 'popularity fallback')}"
    )
    cand = rec_report.get("candidate", {})
    base = rec_report.get("popularity_baseline", {})
    if cand and base:
        st.write(
            f"Recall@{rec_report.get('k', 10)}: candidate **{cand.get('recall', float('nan')):.3f}** "
            f"vs popularity {base.get('recall', float('nan')):.3f} · "
            f"beats popularity on NDCG: {rec_report.get('beats_popularity_on_ndcg', 'n/a')}"
        )
    if not recs.empty and "customer_id" in recs.columns:
        options = sorted(recs["customer_id"].unique())
        cid = st.selectbox("Customer", options)
        st.dataframe(recs[recs["customer_id"] == cid])

    st.header("5. Evidence")
    st.caption(evaluation.get("revenue_definition", ""))
    st.caption(
        "Every headline links to docs/claims.json; simulation-backed figures are "
        "never presented as business evidence. See docs/business_recommendations.md."
    )


if __name__ == "__main__":
    main()
