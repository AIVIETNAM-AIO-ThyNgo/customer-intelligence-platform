"""Build the seven reviewable research notebooks from a small declarative spec."""
# ruff: noqa: RUF001  -- notebook prose intentionally uses typographic punctuation

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOKS = ROOT / "notebooks"

COMMON_CODE = """from pathlib import Path
import json
import pandas as pd

from cip.config import RunConfig
from cip.pipeline import run

ROOT = Path.cwd()
if not (ROOT / 'pyproject.toml').exists():
    ROOT = ROOT.parent
ARTIFACTS = ROOT / 'data' / 'processed' / 'notebook_demo'
if not (ARTIFACTS / 'manifest.json').exists():
    run(config=RunConfig(output_dir=ARTIFACTS, synthetic_customers=300, bootstrap_samples=50),
        k_values=range(2, 5))
manifest = json.loads((ARTIFACTS / 'manifest.json').read_text())
evaluation = json.loads((ARTIFACTS / 'evaluation.json').read_text())
print({'run_id': manifest['run_id'], 'source': manifest['data_source'],
       'simulation': manifest['is_simulation'], 'rows': manifest['row_count']})
"""

SPECS = [
    (
        "00_data_audit_and_problem_definition.ipynb",
        "Data Audit and Problem Definition",
        "What population and transaction semantics can this source support?",
        "The estimands are descriptive transaction counts, net revenue and explicit exclusion rates. Synthetic results below are workflow demonstrations, not customer evidence.",
        "pd.DataFrame([manifest['cleaning_audit']]).T.rename(columns={0: 'rows'})",
        "Missing IDs and invalid rows change the eligible population; returns must remain visible in net revenue. The real-data conclusions are in the claim registry.",
    ),
    (
        "01_cohort_retention_and_censoring.ipynb",
        "Cohort Retention and Censoring",
        "How does period retention vary by cohort age when unavailable follow-up is not treated as zero?",
        "Period retention is the share of the acquisition cohort purchasing in a cohort-age month. Cells after the observation month are censored.",
        "cohort = pd.read_parquet(ARTIFACTS / 'cohort_retention.parquet'); cohort.groupby('is_observed', dropna=False).size().rename('cells')",
        "Compare only mature cohorts at a shared age. Month zero is definitional and is not evidence of durable retention.",
    ),
    (
        "02_segmentation_selection_and_stability.ipynb",
        "Segmentation Selection and Stability",
        "Which cluster counts are sufficiently separated, stable and large to describe?",
        "Clustering is exploratory and has no ground truth. Evidence combines silhouette, gap uncertainty, seed ARI and minimum size.",
        "scores = pd.read_parquet(ARTIFACTS / 'segment_selection.parquet'); scores[['k','silhouette','gap','gap_se','stability_mean_ari','minimum_cluster_fraction','gap_one_se_selected']]",
        "The selected k is descriptive. Neutral IDs remain primary; display labels are explicit profile rules, not inferred strategies.",
    ),
    (
        "03_churn_temporal_evaluation.ipynb",
        "Churn Temporal Evaluation",
        "Can pre-snapshot behaviour discriminate and calibrate 90-day no-purchase risk on a later untouched period?",
        "Training, calibration/policy validation and final testing use ordered snapshots. The final test is never used to select the model, calibrator or threshold.",
        "pd.DataFrame({'candidate': evaluation['churn']['candidate'], 'prevalence_baseline': evaluation['churn']['baselines']['prevalence']}).loc[['roc_auc','pr_auc','brier_score','log_loss','ece_10']]",
        "Discrimination does not imply trustworthy intervention response. Inspect calibration and compare the full model with recency-only before accepting complexity.",
    ),
    (
        "04_recommender_temporal_evaluation.ipynb",
        "Recommender Temporal Evaluation",
        "Does item similarity retrieve the next basket better than popularity for the same eligible customers?",
        "Each customer’s last basket is held out. Recall@K, NDCG@K and MAP@K are paired by customer; intervals resample customers.",
        "pd.DataFrame({'candidate': evaluation['recommendation']['candidate'], 'popularity': evaluation['recommendation']['popularity_baseline']})",
        "Offline lift supports a ranking claim only. Conversion, margin and customer experience require an online randomized test.",
    ),
    (
        "05_statistical_comparison_and_decision_policy.ipynb",
        "Statistical Comparison and Decision Policy",
        "What effect sizes and uncertainty support deployment decisions under capacity and cost assumptions?",
        "Final-test customer bootstrap intervals match the target population. No fold-level t-test is used. The policy is a non-causal prioritization heuristic.",
        "pd.DataFrame([evaluation['churn']['roc_auc_interval'], evaluation['churn']['recency_only_auc_effect']], index=['candidate_auc','auc_effect_vs_recency'])",
        "An interval spanning zero is inconclusive, not a failed project. Vary costs and capacity, then estimate treatment lift experimentally.",
    ),
    (
        "06_executive_case_study.ipynb",
        "Executive Case Study",
        "Which decisions are supported now, which require experiments, and how can every headline be reproduced?",
        "The evidence chain is source → cleaning audit → temporal protocol → artifact → claim registry. Simulation outputs demonstrate the workflow only.",
        "pd.DataFrame({'metric':['churn ROC-AUC','recommender NDCG@5','popularity NDCG@5','selected clusters'], 'value':[evaluation['churn']['candidate']['roc_auc'], evaluation['recommendation']['candidate']['ndcg'], evaluation['recommendation']['popularity_baseline']['ndcg'], evaluation['chosen_k']]})",
        "Use churn risk to define a randomized retention trial and pilot recommendations with availability and margin guardrails. Do not infer causal impact from propensity or offline ranking.",
    ),
]


def markdown(text: str) -> dict:
    return {
        "cell_type": "markdown",
        "metadata": {},
        "source": [line + "\n" for line in text.splitlines()],
    }


def code(source: str) -> dict:
    return {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": [line + "\n" for line in source.splitlines()],
    }


def build() -> None:
    NOTEBOOKS.mkdir(exist_ok=True)
    for filename, title, question, estimand, analysis, conclusion in SPECS:
        notebook = {
            "cells": [
                markdown(
                    f"# {title}\n\n**Question.** {question}\n\n**Estimand and evidence status.** {estimand}"
                ),
                code(COMMON_CODE),
                markdown(
                    "## Method, assumptions and diagnostics\n\nThe production implementation is imported from `cip`; no algorithm is copied into this notebook. Temporal boundaries, sampling units and artifact versions are recorded by the pipeline. Results are insufficient when eligible samples lack both outcomes or uncertainty cannot be estimated."
                ),
                code(analysis),
                markdown(
                    f"## Interpretation, limitations and conclusion\n\n{conclusion}\n\nSynthetic results on this page must not be substituted for the real-data values in `docs/claims.json`."
                ),
            ],
            "metadata": {
                "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                "language_info": {"name": "python", "version": "3.11"},
            },
            "nbformat": 4,
            "nbformat_minor": 5,
        }
        (NOTEBOOKS / filename).write_text(json.dumps(notebook, indent=1) + "\n")


if __name__ == "__main__":
    build()
