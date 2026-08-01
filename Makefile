setup:
	python -m pip install -e ".[dev]"
test:
	pytest -q
pipeline:
	python scripts/run_pipeline.py
dashboard:
	streamlit run app/dashboard.py

.PHONY: setup test pipeline dashboard
