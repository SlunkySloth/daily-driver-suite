.PHONY: help setup test lint build-pwa run-hyprdeck run-brief run-recomp-cli

VENV ?= .venv
PY := $(VENV)/bin/python
PYTEST := $(VENV)/bin/pytest
RUFF := $(VENV)/bin/ruff

help:
	@echo "daily-driver-suite targets:"
	@echo "  make setup          - Create .venv, install Python tools + recomp-planner npm deps"
	@echo "  make test           - Run pytest for hyprdeck, commute-brief, recomp-lp + vitest for PWA"
	@echo "  make lint           - Run ruff on Python packages and oxlint on recomp-planner"
	@echo "  make build-pwa      - Build production bundle for recomp-planner PWA"
	@echo "  make run-hyprdeck   - Launch hyprdeck TUI in safe --dry-run mode"
	@echo "  make run-brief      - Generate today's 40-min commute study pack into commute-brief/output"
	@echo "  make run-recomp-cli - Print Wednesday Chicken Day LP meal plan via SciPy"

setup:
	python3 -m venv $(VENV)
	$(VENV)/bin/pip install --upgrade pip
	$(VENV)/bin/pip install -e ./hyprdeck -e ./commute-brief -e ./recomp-planner/python_solver pytest pytest-asyncio ruff
	cd recomp-planner && npm install

test:
	PYTHONPATH=hyprdeck/src $(PYTEST) hyprdeck/tests -v
	PYTHONPATH=commute-brief/src $(PYTEST) commute-brief/tests -v
	PYTHONPATH=recomp-planner/python_solver $(PYTEST) recomp-planner/python_solver/test_recomp_lp.py -v
	cd recomp-planner && npm test

lint:
	$(RUFF) check hyprdeck/src hyprdeck/tests commute-brief/src commute-brief/tests recomp-planner/python_solver
	cd recomp-planner && npm run lint

build-pwa:
	cd recomp-planner && npm run build

run-hyprdeck:
	$(VENV)/bin/hyprdeck --dry-run

run-brief:
	$(VENV)/bin/commute-brief generate --out-dir commute-brief/output

run-recomp-cli:
	$(VENV)/bin/recomp-lp --day wednesday
