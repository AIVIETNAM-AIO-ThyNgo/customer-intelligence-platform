"""Contract checks for the research/production separation."""

from __future__ import annotations

import json
from pathlib import Path

EXPECTED = [
    "00_data_audit_and_problem_definition.ipynb",
    "01_cohort_retention_and_censoring.ipynb",
    "02_segmentation_selection_and_stability.ipynb",
    "03_churn_temporal_evaluation.ipynb",
    "04_recommender_temporal_evaluation.ipynb",
    "05_statistical_comparison_and_decision_policy.ipynb",
    "06_executive_case_study.ipynb",
]
FORBIDDEN = ("def make_churn_dataset", "def evaluate_recommender", "class KMeans")


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    for name in EXPECTED:
        path = root / "notebooks" / name
        if not path.exists():
            raise SystemExit(f"Missing notebook: {name}")
        notebook = json.loads(path.read_text())
        source = "\n".join("".join(cell.get("source", [])) for cell in notebook["cells"])
        if "from cip" not in source:
            raise SystemExit(f"Notebook does not import production code: {name}")
        if any(token in source for token in FORBIDDEN):
            raise SystemExit(f"Notebook duplicates a production implementation: {name}")
        if not all(
            section in source for section in ("Question", "Estimand", "limitations", "conclusion")
        ):
            raise SystemExit(f"Notebook research narrative is incomplete: {name}")
    print(f"Validated {len(EXPECTED)} notebook contracts")


if __name__ == "__main__":
    main()
