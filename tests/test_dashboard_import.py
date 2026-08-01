import importlib.util
from pathlib import Path


def test_dashboard_has_main():
    path = Path(__file__).resolve().parents[1] / "app" / "dashboard.py"
    spec = importlib.util.spec_from_file_location("dashboard", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert hasattr(module, "main")
