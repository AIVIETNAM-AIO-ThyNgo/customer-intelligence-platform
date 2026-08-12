import ast
from pathlib import Path


def test_dashboard_never_fits_models_or_loads_raw_transactions():
    path = Path(__file__).resolve().parents[1] / "app" / "dashboard.py"
    tree = ast.parse(path.read_text())
    imported = {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
    assert "cip.data.loader" not in imported
    assert "cip.action.recommender" not in imported


def test_dashboard_has_main():
    source = (Path(__file__).resolve().parents[1] / "app" / "dashboard.py").read_text()
    assert "def main" in source
