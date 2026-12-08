PYTHON ?= python
VENV ?= .venv
VENV_BIN ?= $(VENV)/bin

.PHONY: help db-up db-down db-logs venv install data features neighbors load migrate api web test e2e compose-build compose-up

help:
	@echo "db-up          Start PostgreSQL 16"
	@echo "db-down        Stop the local containers"
	@echo "venv           Create the Python virtual environment"
	@echo "install        Install Python and web dependencies"
	@echo "data           Build products/interactions from the raw Amazon files"
	@echo "features       Build TF-IDF and user-item matrices"
	@echo "neighbors      Compute the three neighbor components"
	@echo "migrate        Apply Alembic migrations"
	@echo "load           Load processed artifacts into PostgreSQL"
	@echo "api            Run FastAPI with reload"
	@echo "web            Run the Next.js dev server"
	@echo "test           Run backend tests"
	@echo "e2e            Run Playwright tests (API + web must be available)"
	@echo "compose-build  Build the production-style Docker images"
	@echo "compose-up     Start the whole stack with Docker Compose"

db-up:
	docker compose up -d db

db-down:
	docker compose down

db-logs:
	docker compose logs -f db

venv:
	$(PYTHON) -m venv $(VENV)

install: venv
	$(VENV_BIN)/python -m pip install --upgrade pip
	$(VENV_BIN)/python -m pip install -r requirements-dev.txt
	cd web && npm install

data:
	$(VENV_BIN)/python -m pipeline.clean

features:
	$(VENV_BIN)/python -m pipeline.features

neighbors:
	$(VENV_BIN)/python -m pipeline.similarities

migrate:
	cd api && ../$(VENV_BIN)/python -m alembic upgrade head

load:
	$(VENV_BIN)/python -m pipeline.load_db

api:
	cd api && ../$(VENV_BIN)/python -m uvicorn app.main:app --reload --port 8000

web:
	cd web && npm run dev

test:
	cd api && ../$(VENV_BIN)/python -m pytest

e2e:
	cd web && npm run test:e2e

compose-build:
	docker compose build

compose-up:
	docker compose up -d --build
