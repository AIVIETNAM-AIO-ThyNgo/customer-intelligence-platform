"""Offline verification of the dependency-available modules (no duckdb/pyarrow/
streamlit/pytest needed). Mirrors the pytest assertions for the ML/stats core
and computes RFM features in pandas (standing in for the DuckDB SQL layer).
"""
# ruff: noqa: E402  -- legacy script inserts src/ on sys.path before importing cip

import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "src")

from cip.data.generate import generate_transactions


# --- inline clean (loader.clean_transactions logic, without importing duckdb) ---
def clean(df):
    df = df.copy()
    df = df[(df["quantity"] > 0) & (df["price"] > 0)]
    df["customer_id"] = df["customer_id"].astype(int)
    df["invoice_date"] = pd.to_datetime(df["invoice_date"])
    df["line_revenue"] = df["quantity"] * df["price"]
    return df.reset_index(drop=True)


# --- pandas RFM features (stand-in for sql/customer_features.sql) ---
def pandas_features(tx):
    orders = (
        tx.groupby(["customer_id", "invoice"])
        .agg(order_date=("invoice_date", "min"), order_revenue=("line_revenue", "sum"))
        .reset_index()
    )
    snap = tx["invoice_date"].max()
    f = (
        orders.groupby("customer_id")
        .agg(
            last=("order_date", "max"),
            first=("order_date", "min"),
            frequency=("invoice", "nunique"),
            monetary=("order_revenue", "sum"),
            avg_order_value=("order_revenue", "mean"),
        )
        .reset_index()
    )
    f["recency_days"] = (snap - f["last"]).dt.days.astype(int)
    f["tenure_days"] = (snap - f["first"]).dt.days.astype(int)
    return f[
        ["customer_id", "recency_days", "frequency", "monetary", "avg_order_value", "tenure_days"]
    ]


passed = 0


def check(name, cond):
    global passed
    assert cond, f"FAILED: {name}"
    passed += 1
    print(f"  ok  {name}")


tx = clean(generate_transactions(n_customers=300, seed=1))
print(
    f"[data] {len(tx)} clean transaction lines, "
    f"{tx['customer_id'].nunique()} customers, "
    f"{tx['invoice_date'].min().date()}..{tx['invoice_date'].max().date()}"
)
check(
    "data: line_revenue = qty*price",
    bool((tx["line_revenue"] == tx["quantity"] * tx["price"]).all()),
)
check("data: positive quantity/price", bool((tx["quantity"] > 0).all() and (tx["price"] > 0).all()))

feats = pandas_features(tx)
check("features: recency >= 0", bool((feats["recency_days"] >= 0).all()))
check("features: frequency >= 1", bool((feats["frequency"] >= 1).all()))

# --- segmentation ---
from cip.segmentation.kmeans_segments import (
    RFM_COLUMNS,
    build_rfm,
    evaluate_k,
    fit_segments,
    prepare_matrix,
    recommend_k,
    segment_profile,
)

rfm = build_rfm(feats)
check("seg: rfm columns", list(rfm.columns) == RFM_COLUMNS)
X = prepare_matrix(rfm)
scores = evaluate_k(X, k_values=range(2, 6), seed=42, n_ref=3)
check("seg: evaluate_k rows", set(scores["k"]) == {2, 3, 4, 5})
check("seg: silhouette present", bool(scores["silhouette"].notna().all()))
k = recommend_k(scores)
check("seg: recommend_k in range", k in {2, 3, 4, 5})
_, labels = fit_segments(X, 4, seed=42)
prof = segment_profile(rfm, labels)
check("seg: profile has k rows + label", len(prof) == 4 and "label" in prof.columns)
check("seg: sizes sum to N", int(prof["size"].sum()) == len(rfm))
print(f"[segmentation] chosen k (silhouette) = {k}; k-scores:")
print(scores.to_string(index=False))

# --- scoring ---
from cip.scoring.churn_model import (
    CHURN_FEATURES,
    choose_threshold,
    decide,
    make_churn_dataset,
    predict_churn_proba,
    threshold_sweep,
    train_churn_model,
)

cutoff = tx["invoice_date"].max() - pd.Timedelta(days=120)
Xc, yc = make_churn_dataset(tx, cutoff=cutoff, horizon_days=90)
check("score: feature columns", list(Xc.columns) == CHURN_FEATURES)
check("score: binary label, both classes", set(yc.unique()) == {0, 1})
model = train_churn_model(Xc, yc)
proba = predict_churn_proba(model, Xc)
check("score: proba in [0,1]", bool((proba >= 0).all() and (proba <= 1).all()))
sweep = threshold_sweep(yc.values, proba, cost_fp=1.0, cost_fn=5.0)
t = choose_threshold(sweep)
check("score: threshold in (0,1)", 0.0 < t < 1.0)
d = decide(proba, t)
check("score: decisions binary", set(np.unique(d)).issubset({0, 1}))
print(
    f"[scoring] n={len(Xc)} customers, churn rate={yc.mean():.2f}, "
    f"cost-optimal threshold={t}, flagged={int(d.sum())}"
)

# --- action ---
from cip.action.recommender import build_user_item, fit_item_neighbors, recommend

data = build_user_item(tx)
check("action: matrix shape", data.matrix.shape == (len(data.customer_ids), len(data.stock_codes)))
m = fit_item_neighbors(data, metric="cosine", n_neighbors=10)
cid = data.customer_ids[0]
recs = recommend(data, m, cid, n=5)
u = data.customer_ids.index(cid)
owned = {data.stock_codes[i] for i in range(len(data.stock_codes)) if data.matrix[u, i] > 0}
check(
    "action: <=5 recs, none owned, all valid",
    len(recs) <= 5
    and all(r not in owned for r in recs)
    and all(r in data.stock_codes for r in recs),
)
print(f"[action] customer {cid} recommendations (cosine KNN): {recs}")

# --- evaluation ---
from sklearn.dummy import DummyClassifier

from cip.evaluation.stats import bootstrap_ci, compare_models, cross_val_scores
from cip.scoring.churn_model import build_pipeline

cand = cross_val_scores(build_pipeline(), Xc, yc, cv=5, scoring="roc_auc", seed=42)
base = cross_val_scores(
    DummyClassifier(strategy="stratified", random_state=42),
    Xc,
    yc,
    cv=5,
    scoring="roc_auc",
    seed=42,
)
check("eval: 5 cv folds", len(cand) == 5)
comp = compare_models(base, cand)
check(
    "eval: comparison keys",
    {"mean_baseline", "mean_candidate", "p_value", "significant"}.issubset(comp),
)
lo, hi = bootstrap_ci(cand, n_boot=2000, ci=0.95, seed=42)
check("eval: CI ordered + brackets mean", lo <= cand.mean() <= hi)
print(
    f"[evaluation] candidate AUC={comp['mean_candidate']:.3f} vs baseline={comp['mean_baseline']:.3f} "
    f"| p={comp['p_value']:.4g} significant={comp['significant']} | 95% CI=[{lo:.3f},{hi:.3f}]"
)

# also validate compare_models detects a clear difference (unit-style)
r = compare_models(
    np.array([0.50, 0.51, 0.49, 0.50, 0.52]), np.array([0.70, 0.72, 0.68, 0.71, 0.69])
)
check("eval: detects significant lift", r["significant"] is True and r["mean_diff"] > 0)

print(f"\nCORE VERIFICATION: {passed} checks passed.")
