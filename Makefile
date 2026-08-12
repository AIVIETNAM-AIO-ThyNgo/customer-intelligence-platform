# Reproducible, locked setup. Python is pinned to 3.11 via .python-version and
# dependencies are installed from uv.lock (NOT resolved fresh), so a clean
# checkout reproduces the exact environment used for evaluation (FR-027, CHK009).
# Requires uv (https://docs.astral.sh/uv/); install it once with:
#   curl -LsSf https://astral.sh/uv/install.sh | sh
setup:
	uv python install 3.11
	uv sync --locked --all-extras
test:
	PYTHONPATH=src uv run pytest --cov=cip --cov-report=term-missing
check:
	uv run ruff check .
	uv run ruff format --check .
	uv run mypy src app scripts
pipeline:
	PYTHONPATH=src uv run python scripts/run_pipeline.py --data-source synthetic
dashboard:
	PYTHONPATH=src uv run streamlit run app/dashboard.py

.PHONY: setup test check pipeline dashboard
