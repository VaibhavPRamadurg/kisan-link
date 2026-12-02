.PHONY: api web check backend-check frontend-check migrate

PY := .venv/bin

api:
	cd backend && ../$(PY)/uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

web:
	cd frontend && npm run dev

migrate:
	cd backend && ../$(PY)/alembic upgrade head

backend-check:
	cd backend && ../$(PY)/ruff check . && ../$(PY)/ruff format --check . && ../$(PY)/mypy app && ../$(PY)/pytest

frontend-check:
	cd frontend && npm run lint && npm run typecheck && npm run build

check: backend-check frontend-check
