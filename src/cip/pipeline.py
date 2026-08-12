"""Reproducible end-to-end evidence pipeline."""

from __future__ import annotations

import logging
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from cip.action.recommender import evaluate_recommender, temporal_last_basket_split
from cip.artifacts import artifact_inventory, write_json
from cip.config import PROJECT_ROOT, RunConfig
from cip.data.contracts import CleaningAudit
from cip.data.loader import get_duckdb_connection, load_transactions
from cip.evaluation.stats import (
    binary_metrics,
    customer_bootstrap_interval,
    paired_customer_bootstrap,
)
from cip.provenance import build_manifest, pseudonymise_customer_id
from cip.scoring.churn_model import (
    PlattCalibrator,
    choose_temporal_snapshots,
    choose_threshold,
    decide,
    make_churn_dataset,
    predict_churn_proba,
    threshold_sweep,
    train_churn_model,
)
from cip.segmentation.kmeans_segments import (
    build_rfm,
    evaluate_k,
    fit_segments,
    prepare_matrix,
    recommend_k,
    segment_profile,
)
from cip.sql_layer.analytics import cohort_retention, cumulative_customer_revenue, customer_features

LOGGER = logging.getLogger("cip.pipeline")


def _policy_metrics(
    y: np.ndarray, probability: np.ndarray, threshold: float, cost_fp: float, cost_fn: float
) -> dict:
    prediction = decide(probability, threshold)
    tp = int(((prediction == 1) & (y == 1)).sum())
    fp = int(((prediction == 1) & (y == 0)).sum())
    tn = int(((prediction == 0) & (y == 0)).sum())
    fn = int(((prediction == 0) & (y == 1)).sum())
    return {
        "threshold": threshold,
        "true_positive": tp,
        "false_positive": fp,
        "true_negative": tn,
        "false_negative": fn,
        "contacted": int(prediction.sum()),
        "contact_fraction": float(prediction.mean()),
        "heuristic_cost": float(fp * cost_fp + fn * cost_fn),
        "warning": "Propensity prioritisation is non-causal; intervention lift requires randomised evidence.",
    }


def _churn_evaluation(
    transactions: pd.DataFrame, config: RunConfig
) -> tuple[dict, pd.DataFrame, dict]:
    snapshots = choose_temporal_snapshots(
        transactions,
        horizon_days=config.horizon_days,
        spacing_days=config.snapshot_spacing_days,
    )
    datasets = {
        role: make_churn_dataset(transactions, cutoff=cutoff, horizon_days=config.horizon_days)
        for role, cutoff in (
            ("train", snapshots.train),
            ("validation", snapshots.validation),
            ("test", snapshots.test),
        )
    }
    X_train, y_train = datasets["train"]
    X_validation, y_validation = datasets["validation"]
    X_test, y_test = datasets["test"]
    model = train_churn_model(X_train, y_train, seed=config.seed)
    validation_raw = predict_churn_proba(model, X_validation)
    calibrator = PlattCalibrator().fit(validation_raw, y_validation)
    validation_probability = calibrator.predict(validation_raw)
    sweep = threshold_sweep(
        y_validation,
        validation_probability,
        config.offer_cost,
        config.missed_opportunity_cost,
        config.contact_capacity_fraction,
    )
    threshold = choose_threshold(sweep)
    test_probability = calibrator.predict(predict_churn_proba(model, X_test))

    recency_model = train_churn_model(X_train[["recency_days"]], y_train, seed=config.seed)
    recency_calibrator = PlattCalibrator().fit(
        predict_churn_proba(recency_model, X_validation[["recency_days"]]),
        y_validation,
    )
    recency_probability = recency_calibrator.predict(
        predict_churn_proba(recency_model, X_test[["recency_days"]])
    )
    prevalence_probability = np.repeat(float(y_train.mean()), len(y_test))
    metrics = binary_metrics(y_test.to_numpy(), test_probability)
    baselines = {
        "prevalence": binary_metrics(y_test.to_numpy(), prevalence_probability),
        "recency_only": binary_metrics(y_test.to_numpy(), recency_probability),
    }
    report = {
        "estimand": f"risk of no purchase in the {config.horizon_days} days after an as-of snapshot",
        "snapshots": snapshots.to_dict(),
        "populations": {role: len(value[0]) for role, value in datasets.items()},
        "candidate": metrics,
        "baselines": baselines,
        "roc_auc_interval": customer_bootstrap_interval(
            y_test.to_numpy(),
            test_probability,
            n_boot=config.bootstrap_samples,
            seed=config.seed,
        ),
        "recency_only_auc_effect": paired_customer_bootstrap(
            y_test.to_numpy(),
            test_probability,
            recency_probability,
            n_boot=config.bootstrap_samples,
            seed=config.seed,
        ),
        "locked_policy": _policy_metrics(
            y_test.to_numpy(),
            test_probability,
            threshold,
            config.offer_cost,
            config.missed_opportunity_cost,
        ),
        "threshold_selected_on": "validation",
        "final_test_used_for_selection": False,
        "calibration_method": "Platt scaling fitted on validation predictions only",
    }
    scored = X_test.copy()
    scored["churned"] = y_test
    scored["churn_risk"] = test_probability
    scored["prioritised"] = decide(test_probability, threshold)
    bundle = {
        "model": model,
        "calibrator": calibrator,
        "threshold": threshold,
        "snapshots": snapshots.to_dict(),
    }
    return report, scored, bundle


def run(
    output_dir: Path | str | None = None,
    transactions: pd.DataFrame | None = None,
    k_values=range(2, 9),
    config: RunConfig | None = None,
) -> dict:
    """Execute the pipeline; injected transactions are intended for tests only."""

    if config is None:
        config = RunConfig(output_dir=Path(output_dir) if output_dir else RunConfig().output_dir)
    elif output_dir is not None:
        config = RunConfig(**{**config.__dict__, "output_dir": Path(output_dir)})
    config.validate()
    destination = Path(config.output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    LOGGER.info("starting evidence pipeline source=%s output=%s", config.data_source, destination)

    if transactions is None:
        tx, audit = load_transactions(
            config.data_source,
            path=config.input_path,
            synthetic_customers=config.synthetic_customers,
            seed=config.seed,
        )
    else:
        tx = transactions.copy()
        audit = CleaningAudit(
            len(tx),
            len(tx),
            0,
            0,
            0,
            0,
            0,
            int(tx["is_return"].sum()),
            int(tx["invoice"].astype(str).str.startswith("C").sum()),
        )
    connection = get_duckdb_connection(tx)
    cohort = cohort_retention(connection)
    features = customer_features(connection)
    revenue = cumulative_customer_revenue(connection)
    cohort.to_parquet(destination / "cohort_retention.parquet", index=False)
    revenue.to_parquet(destination / "cumulative_customer_revenue.parquet", index=False)

    rfm = build_rfm(features)
    segment_matrix = prepare_matrix(rfm)
    k_scores = evaluate_k(segment_matrix, k_values, seed=config.seed, n_ref=12, stability_repeats=8)
    chosen_k = recommend_k(k_scores)
    segment_model, labels = fit_segments(segment_matrix, chosen_k, seed=config.seed)
    profile = segment_profile(rfm, labels)
    k_scores.to_parquet(destination / "segment_selection.parquet", index=False)
    profile.to_parquet(destination / "segment_profile.parquet", index=False)

    churn_report, churn_scores, churn_bundle = _churn_evaluation(tx, config)
    recommendation_report, recommendation_users, recommendation_rows = evaluate_recommender(
        temporal_last_basket_split(tx),
        k=config.recommendation_k,
        mode=config.recommendation_mode,
        n_boot=config.bootstrap_samples,
        seed=config.seed,
    )
    recommendations = pd.DataFrame(recommendation_rows)

    segment_by_customer = dict(zip(rfm.index.astype(int), labels, strict=False))
    customer_table = features.set_index("customer_id").join(
        churn_scores[["churn_risk", "prioritised"]], how="left"
    )
    customer_table["segment"] = customer_table.index.map(segment_by_customer).astype("Int64")
    customer_table = customer_table.reset_index()
    if config.pseudonymise_ids:
        mapping = {
            value: pseudonymise_customer_id(value) for value in customer_table["customer_id"]
        }
        customer_table["customer_id"] = customer_table["customer_id"].map(mapping)
        if not recommendations.empty:
            recommendations["customer_id"] = recommendations["customer_id"].map(mapping)
        recommendation_users["customer_id"] = recommendation_users["customer_id"].map(mapping)
    customer_table.to_parquet(destination / "customer_features.parquet", index=False)
    recommendations.to_parquet(destination / "recommendations.parquet", index=False)
    recommendation_users.to_parquet(
        destination / "recommendation_user_metrics.parquet", index=False
    )
    joblib.dump(churn_bundle, destination / "churn_model.joblib")
    joblib.dump(
        {"model": segment_model, "chosen_k": chosen_k}, destination / "segment_model.joblib"
    )

    evaluation = {
        "artifact_schema_version": "1.0.0",
        "is_simulation": config.data_source == "synthetic",
        "chosen_k": chosen_k,
        "segmentation": {
            "selection_rule": "gap one-SE subject to stability and minimum-size checks",
            "selected_k": chosen_k,
        },
        "churn": churn_report,
        "recommendation": recommendation_report,
        "retention_definition": "period retention: purchase activity in each cohort-age month",
        "revenue_definition": "historical cumulative net transaction revenue; not lifetime value",
    }
    write_json(destination / "evaluation.json", evaluation)
    artifacts = artifact_inventory(destination)
    manifest = build_manifest(
        config=config.to_dict(),
        transactions=tx,
        cleaning_audit=audit.to_dict(),
        project_root=PROJECT_ROOT,
        input_path=config.input_path,
        artifacts=artifacts,
    )
    write_json(destination / "manifest.json", manifest)
    LOGGER.info(
        "completed evidence pipeline run_id=%s artifacts=%d", manifest["run_id"], len(artifacts)
    )
    return {"manifest": manifest, "evaluation": evaluation}
