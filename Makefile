SHELL := /bin/bash
PY := backend/.venv/bin/python
PIP := backend/.venv/bin/pip
ALEMBIC := backend/.venv/bin/alembic
PYTEST := backend/.venv/bin/pytest
P ?= linkedin

.DEFAULT_GOAL := help

.PHONY: help setup backend frontend db build test test-api test-web run dev-api dev-web check platforms login browsers clean enrich reindex dedupe dedupe-apply companies

help:
	@echo "TalentLink — local job finder"
	@echo ""
	@echo "  make setup      Create the venv and install backend + frontend deps"
	@echo "  make db         Apply Alembic migrations"
	@echo "  make build      Type-check and build the frontend"
	@echo "  make test       Run backend and frontend tests"
	@echo "  make run        Serve API + built frontend on 127.0.0.1:8000"
	@echo "  make dev-api    Run the API with reload"
	@echo "  make dev-web    Run the Vite dev server"
	@echo "  make check      Show database status"
	@echo "  make platforms  List supported platforms"
	@echo "  make enrich     Re-parse stored JDs for salary and experience"
	@echo "  make reindex    Recompute normalised fields and rebuild the search index"
	@echo "  make dedupe     Report cross-portal duplicate jobs (dry run)"
	@echo "  make dedupe-apply  Merge cross-portal duplicate jobs"
	@echo "  make companies  Refresh cached company signals (local only)"
	@echo "  make login P=linkedin   Open a headed window for manual sign-in"
	@echo "  make browsers   Install Playwright Firefox + Chromium builds (once)"
	@echo "  make clean      Remove build output and caches"

setup: backend frontend db

backend:
	python3 -m venv backend/.venv
	$(PIP) install --upgrade pip
	$(PIP) install -e "backend[dev]"

frontend:
	cd frontend && npm install

db:
	cd backend && .venv/bin/alembic upgrade head

build:
	cd frontend && npm run build

test: test-api test-web

test-api:
	cd backend && .venv/bin/pytest

test-web:
	cd frontend && npm test

run:
	$(PY) -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000

dev-api:
	$(PY) -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload

dev-web:
	cd frontend && npm run dev

check:
	cd backend && .venv/bin/python -m app.cli check

platforms:
	cd backend && .venv/bin/python -m app.cli platforms

enrich:
	cd backend && .venv/bin/python -m app.cli enrich

reindex:
	cd backend && .venv/bin/python -m app.cli reindex

dedupe:
	cd backend && .venv/bin/python -m app.cli dedupe

dedupe-apply:
	cd backend && .venv/bin/python -m app.cli dedupe --apply

companies:
	cd backend && .venv/bin/python -m app.cli companies

login:
	cd backend && .venv/bin/python -m app.cli login $(P)

browsers:
	cd backend && .venv/bin/playwright install firefox chromium

clean:
	rm -rf frontend/dist backend/.pytest_cache backend/.ruff_cache
	find backend -type d -name __pycache__ -prune -exec rm -rf {} +
