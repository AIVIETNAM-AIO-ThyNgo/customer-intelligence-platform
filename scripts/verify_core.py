"""Offline verification of the pure-pandas core (no duckdb/streamlit/pytest needed).

Mirrors the pytest assertions for the data contract, segmentation, scoring, action
and evaluation modules, and computes RFM features in pandas (standing in for the
DuckDB SQL layer). Run with: PYTHONPATH=src python scripts/verify_core.py
"""
# ruff: noqa: E402  -- legacy script inserts src/ on sys.path before importing cip

import sys

import numpy as np

sys.path.insert(0, "src")

from cip.data.contracts import clean_transactions
from cip.data.generate import generate_transactions


# --- pandas RFM features (stand-in for sql/customer_features.sql) ---
def pandas_features(tx):
    purchases = tx[~tx["is_return"]]
    orders = (
        purchases.groupby(["customer_id", "invoice"])
        .agg(order_date=("invoice_date", "min"), order_revenue=("net_revenue", "sum"))
        .reset_index()
    )
    snap = purchases["invoice_date"].max()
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


tx, audit = clean_transactions(generate_transactions(n_customers=300, seed=1))
print(
    f"[data] {len(tx)} clean transaction lines, "
    f"{tx['customer_id'].nunique()} customers, "
    f"{tx['invoice_date'].min().date()}..{tx['invoice_date'].max().date()}"
)
check(
    "data: net_revenue = qty*price",
    bool(np.allclose(tx["net_revenue"], tx["quantity"] * tx["price"])),
)
check("data: positive prices", bool((tx["price"] > 0).all()))
check("data: no zero-quantity lines", bool((tx["quantity"] != 0).all()))
check(
    "data: returns flagged as negative-quantity",
    bool((tx.loc[tx["is_return"], "quantity"] < 0).all()),
)
check("data: audit accounts for every input row", audit.output_rows <= audit.input_rows)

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
    choose_temporal_snapshots,
    choose_threshold,
    decide,
    make_churn_dataset,
    predict_churn_proba,
    threshold_sweep,
    train_churn_model,
)

snapshots = choose_temporal_snapshots(tx, horizon_days=90)
cutoff = snapshots.test
Xc, yc = make_churn_dataset(tx, cutoff=cutoff, horizon_days=90)
check("score: feature columns", list(Xc.columns) == CHURN_FEATURES)
check("score: binary label, both classes", set(yc.unique()) == {0, 1})
model = train_churn_model(Xc, yc)
proba = predict_churn_proba(model, Xc)
check("score: proba in [0,1]", bool((proba >= 0).all() and (proba <= 1).all()))
sweep = threshold_sweep(yc.to_numpy(), proba, cost_fp=1.0, cost_fn=5.0)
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
rec_objects = recommend(data, m, cid, n=5, mode="discovery")
recs = [item.stock_code for item in rec_objects]
u = data.customer_ids.index(cid)
owned = {data.stock_codes[i] for i in range(len(data.stock_codes)) if data.matrix[u, i] > 0}
check(
    "action: <=5 recs, none owned (discovery), all valid",
    len(recs) <= 5
    and all(r not in owned for r in recs)
    and all(r in data.stock_codes for r in recs),
)
check("action: every rec carries an explanation", all(item.explanation for item in rec_objects))
check("action: no duplicate recommendations", len(set(recs)) == len(recs))
print(f"[action] customer {cid} discovery recommendations (cosine item-item): {recs}")

# --- evaluation ---
# Uses the current cip.evaluation.stats API: customer-level bootstrap intervals and
# paired customer bootstrap against a stratified-dummy baseline on a temporal holdout.
from sklearn.dummy import DummyClassifier

from cip.evaluation.stats import (
    binary_metrics,
    customer_bootstrap_interval,
    paired_customer_bootstrap,
)

baseline_model = DummyClassifier(strategy="stratified", random_state=42).fit(Xc, yc)
baseline_proba = baseline_model.predict_proba(Xc)[:, 1]

metrics = binary_metrics(yc.to_numpy(), proba)
check("eval: metric keys", {"roc_auc", "pr_auc", "brier_score", "ece_10"}.issubset(metrics))
check("eval: roc_auc in [0,1]", 0.0 <= float(metrics["roc_auc"]) <= 1.0)  # type: ignore[arg-type]

interval = customer_bootstrap_interval(yc.to_numpy(), proba, n_boot=300, seed=42)
check(
    "eval: CI ordered + brackets estimate",
    float(interval["lower"]) <= float(interval["estimate"]) <= float(interval["upper"]),
)
check("eval: customer sampling unit", interval["sampling_unit"] == "customer")

effect = paired_customer_bootstrap(yc.to_numpy(), proba, baseline_proba, n_boot=300, seed=42)
check("eval: paired effect keys", {"effect", "lower", "upper"}.issubset(effect))
check("eval: candidate beats stratified dummy", float(effect["effect"]) > 0)
print(
    f"[evaluation] candidate AUC={float(interval['estimate']):.3f} "
    f"95% CI=[{float(interval['lower']):.3f},{float(interval['upper']):.3f}] "
    f"| paired lift vs dummy={float(effect['effect']):.3f} "
    f"[{float(effect['lower']):.3f},{float(effect['upper']):.3f}]"
)

print(f"\nCORE VERIFICATION: {passed} checks passed.")
