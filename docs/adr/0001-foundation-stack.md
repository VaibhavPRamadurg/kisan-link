# ADR 0001 — Foundation stack and layout

## Status

Accepted for Phase 0.

## Decision

- The web app is React, Vite, TypeScript, and Tailwind CSS.
- The API is FastAPI with Pydantic, SQLAlchemy 2.x, and Alembic.
- The database is PostgreSQL.
- The API is versioned under `/api/v1` and documented by the generated OpenAPI schema.
- Backend lint and format use Ruff. Backend types use mypy. Backend tests use Pytest.
- Frontend lint uses Oxlint, which is what the current Vite template provides. Typecheck uses `tsc`. Production build uses Vite.
- End-to-end tests will use Playwright. The framework is not installed in Phase 0 because there is no critical user journey yet.
- The Python project targets 3.12. The checked local environment uses a 3.12 virtualenv at `.venv`.

## Why

These choices are fixed in `AGENTS.md`. Oxlint is the linter shipped with the Vite template used to scaffold the frontend, so adding ESLint on top would duplicate the same job.

## Consequences

A later phase that needs a different linter, package manager, or Python version needs a new ADR. Playwright setup is part of the first phase that has a runnable multi-step journey, which is Phase 1.
