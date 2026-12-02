# Kisan Link

Kisan Link is a role-based marketplace and support platform for farmers, consumers, and administrators.

This repository is the Phase 0 foundation. You can run the web shell, the API, and local PostgreSQL. You cannot yet register, list produce, identify a crop, see a market price, place an order, or pay. Those features start in later phases, and each phase waits for approval.

## Prerequisites

- Python 3.12
- Node.js 22 or newer
- Docker, for local PostgreSQL

The API virtualenv is created with Python 3.12 even if a newer Python is also installed.

## Start PostgreSQL

From the repository root:

```bash
cp .env.example .env
docker compose up -d
```

The database listens on `localhost:5432`. The user, password, and database name are `kisan`, `kisan`, and `kisan_link`. Those values are for this local database only.

## Start the API

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e "./backend[dev]"
cd backend
alembic upgrade head
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

- Health: <http://127.0.0.1:8000/api/v1/health>
- OpenAPI: <http://127.0.0.1:8000/docs>

`alembic upgrade head` applies `0001_baseline`, which creates Alembic's version table and no application tables.

## Start the web app

In a second terminal, from the repository root:

```bash
cd frontend
npm install
npm run dev
```

Open <http://localhost:5173>. The dev server proxies `/api` to the API, so the page can read health without a published browser URL.

## Checks

From the repository root, with the virtualenv created and frontend dependencies installed:

```bash
make check
```

That runs Ruff, mypy, Pytest, Oxlint, TypeScript, and the production web build. Pytest expects PostgreSQL to be up.

Useful pieces:

```bash
make backend-check
make frontend-check
make migrate
```

## Where to read next

- `AGENTS.md` — standing instructions for anyone changing the product
- `IMPLEMENTATION_PLAN.md` — phase scope and stop gates
- `docs/architecture.md` — domains and dependency direction
- `docs/erd.md` — conceptual data model
- `docs/api-conventions.md` — errors, pagination, money, and time
- `docs/role-matrix.md` — who will be allowed to do what
- `docs/adr/` — decisions already accepted

## Not in this phase

No remote repository is configured. Do not commit secrets. `.env` is ignored; `.env.example` is the safe template.
