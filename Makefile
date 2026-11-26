# CREO developer shortcuts. Works with GNU make on Linux/macOS/Git-Bash.
.PHONY: help install install-ai dev-backend dev-frontend test test-backend test-frontend lint lint-backend lint-frontend format samples docker-up docker-down

help:
	@echo "CREO - AI Retail Creative Studio"
	@echo ""
	@echo "  make install         install backend core deps + frontend deps"
	@echo "  make install-ai      additionally install torch / diffusers / rembg"
	@echo "  make dev-backend     run FastAPI with hot reload on :8000"
	@echo "  make dev-frontend    run Vite dev server on :5173"
	@echo "  make test            run backend + frontend test suites"
	@echo "  make lint            ruff + eslint"
	@echo "  make format          ruff format + ruff --fix"
	@echo "  make samples         regenerate docs/samples creatives"
	@echo "  make docker-up       docker compose up --build"
	@echo "  make docker-down     docker compose down"

install:
	python -m pip install -r backend/requirements.txt -r backend/requirements-dev.txt
	cd frontend && npm ci

install-ai:
	python -m pip install -r backend/requirements-ai.txt

dev-backend:
	cd backend && python -m uvicorn main:app --reload --port 8000

dev-frontend:
	cd frontend && npm run dev

test: test-backend test-frontend

test-backend:
	cd backend && python -m pytest -q

test-frontend:
	cd frontend && npm test

lint: lint-backend lint-frontend

lint-backend:
	cd backend && ruff check . && ruff format --check .

lint-frontend:
	cd frontend && npm run lint

format:
	cd backend && ruff format . && ruff check --fix .

samples:
	python scripts/generate_samples.py

docker-up:
	docker compose up --build

docker-down:
	docker compose down
