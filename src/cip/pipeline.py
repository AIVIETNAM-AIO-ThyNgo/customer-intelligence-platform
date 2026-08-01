import json
from pathlib import Path

import pandas as pd
from sklearn.dummy import DummyClassifier

from cip.config import PROCESSED_DIR
from cip.data.loader import get_duckdb_connection, load_transactions
from cip.sql_layer.analytics import cohort_retention, customer_features
from cip.segmentation.kmeans_segments import (
    build_rfm, prepare_matrix, evaluate_k, recommend_k, fit_segments, segment_profile,
)
from cip.scoring.churn_model import (
    make_churn_dataset, build_pipeline, train_churn_model,
    predict_churn_proba, threshold_sweep, choose_threshold, decide, CHURN_FEATURES,
)
from cip.evaluation.stats import cross_val_scores, compare_models, bootstrap_ci


def run(output_dir, transactions: pd.DataFrame | None = None,
        k_values=range(2, 9)) -> dict:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    tx = transactions if transactions is not None else load_transactions()
    con = get_duckdb_connection(tx)

    # --- SQL layer artifacts ---
    cohort = cohort_retention(con)
    feats = customer_features(con)
    cohort.to_parquet(output_dir / "cohort_retention.parquet", index=False)

    # --- Segmentation ---
    rfm = build_rfm(feats)
    X_seg = prepare_matrix(rfm)
    k_scores = evaluate_k(X_seg, k_values=k_values, seed=42, n_ref=5)
    chosen_k = recommend_k(k_scores)
    _, labels = fit_segments(X_seg, chosen_k, seed=42)
    profile = segment_profile(rfm, labels)
    seg_map = dict(zip(rfm.index.tolist(), labels.tolist()))
    label_map = dict(zip(profile["segment"], profile["label"]))
    k_scores.to_parquet(output_dir / "k_scores.parquet", index=False)
    profile.to_parquet(output_dir / "segment_profile.parquet", index=False)

    # --- Scoring (churn) ---
    cutoff = tx["invoice_date"].max() - pd.Timedelta(days=120)
    X_churn, y_churn = make_churn_dataset(tx, cutoff=cutoff, horizon_days=90)
    model = train_churn_model(X_churn, y_churn, seed=42)
    proba = predict_churn_proba(model, X_churn)
    sweep = threshold_sweep(y_churn.values, proba, cost_fp=1.0, cost_fn=5.0)
    threshold = choose_threshold(sweep)
    decisions = decide(proba, threshold)
    proba_map = dict(zip(X_churn.index.tolist(), proba.tolist()))
    dec_map = dict(zip(X_churn.index.tolist(), decisions.tolist()))

    # --- Evaluation gate: candidate model vs a stratified baseline ---
    candidate_scores = cross_val_scores(build_pipeline(), X_churn, y_churn,
                                        cv=5, scoring="roc_auc", seed=42)
    baseline_scores = cross_val_scores(
        DummyClassifier(strategy="stratified", random_state=42),
        X_churn, y_churn, cv=5, scoring="roc_auc", seed=42)
    comparison = compare_models(baseline_scores, candidate_scores)
    auc_lo, auc_hi = bootstrap_ci(candidate_scores, n_boot=2000, ci=0.95, seed=42)

    # --- Enriched customer table for the dashboard ---
    enriched = feats.copy()
    enriched["segment"] = enriched["customer_id"].map(seg_map).astype("Int64")
    enriched["segment_label"] = enriched["segment"].map(label_map)
    enriched["churn_proba"] = enriched["customer_id"].map(proba_map)
    enriched["decision"] = enriched["customer_id"].map(dec_map).astype("Int64")
    enriched.to_parquet(output_dir / "customer_features.parquet", index=False)

    evaluation = {
        "chosen_k": int(chosen_k),
        "threshold": float(threshold),
        "model_comparison": comparison,
        "auc_ci": [auc_lo, auc_hi],
    }
    (output_dir / "evaluation.json").write_text(json.dumps(evaluation, indent=2))
    return evaluation


if __name__ == "__main__":
    print(json.dumps(run(PROCESSED_DIR), indent=2))
