import json
import pandas as pd
from cip.pipeline import run
from cip.data.generate import generate_transactions
from cip.data.loader import clean_transactions


def test_run_writes_all_artifacts(tmp_path):
    tx = clean_transactions(generate_transactions(n_customers=300, seed=1))
    result = run(tmp_path, transactions=tx, k_values=range(2, 5))

    for name in ["cohort_retention.parquet", "customer_features.parquet",
                 "segment_profile.parquet", "k_scores.parquet", "evaluation.json"]:
        assert (tmp_path / name).exists(), name

    feats = pd.read_parquet(tmp_path / "customer_features.parquet")
    for col in ["segment", "segment_label", "churn_proba", "decision"]:
        assert col in feats.columns

    evaluation = json.loads((tmp_path / "evaluation.json").read_text())
    assert "model_comparison" in evaluation
    assert evaluation["chosen_k"] in {2, 3, 4}
    assert 0.0 < evaluation["threshold"] < 1.0
    assert result["chosen_k"] == evaluation["chosen_k"]
