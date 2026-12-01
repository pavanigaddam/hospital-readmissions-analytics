.PHONY: install run dashboard test lint format clean

install:
	pip install -e ".[dashboard,dev]"

run:
	readmit run

dashboard:
	streamlit run app/dashboard.py

test:
	pytest --cov=readmissions --cov-report=term-missing

lint:
	ruff check .
	ruff format --check .

format:
	ruff format .
	ruff check --fix .

clean:
	rm -rf .pytest_cache .ruff_cache .coverage build dist src/*.egg-info
