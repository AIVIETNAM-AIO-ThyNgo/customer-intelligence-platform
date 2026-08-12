import json

from cip.artifacts import load_bundle
from cip.config import RunConfig
from cip.pipeline import run


def test_pipeline_writes_traceable_versioned_artifacts(tmp_path, transactions):
    config = RunConfig(
        output_dir=tmp_path,
        synthetic_customers=240,
        bootstrap_samples=50,
        contact_capacity_fraction=0.30,
    )
    result = run(config=config, transactions=transactions, k_values=range(2, 5))
    manifest = json.loads((tmp_path / "manifest.json").read_text())
    assert manifest["artifact_schema_version"] == "1.0.0"
    assert manifest["artifacts"]
    assert result["evaluation"]["churn"]["final_test_used_for_selection"] is False
    assert result["evaluation"]["churn"]["threshold_selected_on"] == "validation"
    bundle = load_bundle(tmp_path)
    assert not bundle["customers"].empty
    assert bundle["customers"]["customer_id"].str.startswith("cust_").all()
