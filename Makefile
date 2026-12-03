.PHONY: setup doctor verify-fast verify test test-all eval bench train report run demo handoff freeze-check clean

VENV := .venv
PYTHON := $(shell if [ -x "$(VENV)/bin/python" ]; then echo "$(VENV)/bin/python"; else command -v python3; fi)
RUFF := $(shell if [ -x "$(VENV)/bin/ruff" ]; then echo "$(VENV)/bin/ruff"; else command -v ruff; fi)
MYPY := $(shell if [ -x "$(VENV)/bin/mypy" ]; then echo "$(VENV)/bin/mypy"; else command -v mypy; fi)
PYTEST := $(shell if [ -x "$(VENV)/bin/pytest" ]; then echo "$(VENV)/bin/pytest"; else echo "$(PYTHON) -m pytest"; fi)

setup:
	python3 -m venv $(VENV)
	$(VENV)/bin/python -m pip install --upgrade pip
	@if [ -f requirements-dev.lock ]; then \
		$(VENV)/bin/pip install --require-hashes -r requirements-dev.lock || $(VENV)/bin/pip install -r requirements-dev.lock; \
	fi
	$(VENV)/bin/pip install --no-deps -e .

doctor:
	@bash scripts/doctor.sh

verify-fast:
	@$(RUFF) check src tests scripts
	@$(RUFF) format --check src tests scripts
	@$(MYPY) --strict src
	@$(PYTEST) -m "quick or not (slow or perf)"

verify:
	@bash scripts/verify.sh

test:
	@$(PYTEST) -m "not perf" --cov=voxguard --cov-report=term-missing

test-all:
	@HYPOTHESIS_PROFILE=exhaustive $(PYTEST) -m "not perf" --cov=voxguard --cov-report=term-missing

eval:
	@$(PYTHON) -m voxguard eval --out out/eval.json

bench:
	@$(PYTHON) -m voxguard bench --out docs/benchmarks

train:
	@$(PYTHON) -m voxguard train --seed 42

report:
	@$(PYTHON) -m voxguard report --out out/report.html

demo:
	@$(PYTHON) -m voxguard demo --out out

run:
	@mkdir -p out
	docker build -t voxguard .
	docker run --rm -v "$(CURDIR)/out:/app/out" voxguard

handoff:
	@bash scripts/handoff.sh

freeze-check:
	@bash scripts/deadline_guard.sh
	@$(MAKE) verify
	@$(MAKE) test

clean:
	rm -rf out .pytest_cache .mypy_cache .ruff_cache .hypothesis .coverage coverage.xml htmlcov dist build src/*.egg-info
	find . -type d -name "__pycache__" -prune -exec rm -rf {} +
