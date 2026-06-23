.PHONY: install install-lock test check run-notebooks report docker-build docker-check clean

PYTHON ?= python
IMAGE ?= cliprob/garch-var-portfolio-risk:portfolio-check

install:
	$(PYTHON) -m pip install -r requirements.txt

install-lock:
	$(PYTHON) -m pip install -r requirements-lock.txt

test:
	$(PYTHON) -m pytest

check:
	$(PYTHON) -m compileall src
	$(MAKE) test

run-notebooks:
	$(PYTHON) -m jupyter nbconvert --to notebook --execute notebooks/01_data_preparation.ipynb --inplace --ExecutePreprocessor.timeout=900
	$(PYTHON) -m jupyter nbconvert --to notebook --execute notebooks/02_garch_var_modeling.ipynb --inplace --ExecutePreprocessor.timeout=1800

report:
	$(PYTHON) report/generate_report_figures.py

docker-build:
	docker build -t $(IMAGE) .

docker-check:
	docker run --rm $(IMAGE) make check

clean:
	rm -rf .pytest_cache .ruff_cache __pycache__ src/__pycache__ tests/__pycache__
	find . -type d -name "__pycache__" -prune -exec rm -rf {} +
