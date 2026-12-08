PYTHON ?= python
VENV ?= .venv

.PHONY: help db-up db-down db-logs venv install test

help:
	@echo "db-up   Start PostgreSQL 16"
	@echo "db-down Stop PostgreSQL 16"
	@echo "venv    Create the local Python virtual environment"
	@echo "install Install Python dependencies"
	@echo "test    Run the backend test suite"

db-up:
	docker compose up -d db

db-down:
	docker compose down

db-logs:
	docker compose logs -f db

venv:
	$(PYTHON) -m venv $(VENV)

install: venv
	$(VENV)/bin/python -m pip install --upgrade pip
	$(VENV)/bin/python -m pip install -r requirements-dev.txt

test:
	$(VENV)/bin/python -m pytest
