import ast
from pathlib import Path

import pytest

from cip.cli import build_parser, main

REPO = Path(__file__).resolve().parents[1]


def test_package_never_imports_the_unpackaged_scripts_directory():
    """`scripts/` is not installed, so importing it from src/ breaks the console
    script and makes mypy resolve run_pipeline under two module names."""
    for path in (REPO / "src").rglob("*.py"):
        tree = ast.parse(path.read_text())
        modules = {node.module or "" for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
        modules |= {
            alias.name
            for node in ast.walk(tree)
            if isinstance(node, ast.Import)
            for alias in node.names
        }
        assert not any(m == "scripts" or m.startswith("scripts.") for m in modules), path


def test_run_pipeline_script_delegates_to_the_package():
    source = (REPO / "scripts" / "run_pipeline.py").read_text()
    assert "from cip.cli import main" in source


def test_data_source_is_required_with_no_implicit_fallback():
    with pytest.raises(SystemExit):
        build_parser().parse_args([])


def test_parser_defaults_and_choices():
    args = build_parser().parse_args(["--data-source", "synthetic"])
    assert args.data_source == "synthetic"
    assert args.seed == 42
    assert args.recommendation_mode == "replenishment"
    assert args.output_dir == Path("data/processed")


@pytest.mark.parametrize("flag", ["--data-source", "--recommendation-mode"])
def test_invalid_choices_are_rejected(flag):
    with pytest.raises(SystemExit):
        build_parser().parse_args([flag, "nonsense", "--data-source", "synthetic"])


def test_main_accepts_injected_argv():
    with pytest.raises(SystemExit):
        main(["--help"])
