# ADR 0002 — Local PostgreSQL and the migration baseline

## Status

Accepted for Phase 0.

## Decision

- Local PostgreSQL 16 runs through Docker Compose. The database name is `kisan_link`. The user and password `kisan` / `kisan` are local-only defaults published in `.env.example` and `docker-compose.yml`.
- Application configuration reads `DATABASE_URL`. The default matches that local database. A real `.env` is gitignored.
- Alembic revision `0001_baseline` is an empty upgrade. It marks the starting line and creates no application tables. Alembic still creates `alembic_version` when `upgrade head` runs.
- Later schema changes are new revisions. Deployed databases are not edited by hand.
- Constraint names use one SQLAlchemy naming convention, defined on the declarative metadata: `pk_`, `fk_`, `uq_`, `ix_`, and `ck_` prefixes.

## Why

An empty baseline keeps Phase 0 from inventing user or product tables before the identity review. The naming convention avoids Alembic autogenerate churn once those tables exist.

## Consequences

`GET /api/v1/health` returns 503 until PostgreSQL is accepting connections. Production credentials must replace the local URL outside this repository and must not be committed.
