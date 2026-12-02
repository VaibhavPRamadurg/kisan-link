# ADR 0004 — Managed PostgreSQL on Supabase with RLS Defense-in-Depth

## Status

Accepted in Phase 1 (supersedes local-only Docker Postgres assumption for dev/staging, while keeping `docker-compose.yml` available for offline local work).

## Decision

- **Database host:** Use Supabase managed PostgreSQL (`kisan-link`, region `ap-south-1` / Mumbai) via `DATABASE_URL` in local `.env` (gitignored; never committed).
- **Backend & Auth ownership unchanged:** FastAPI + SQLAlchemy 2.x + Alembic remain the canonical API, ORM, and migration layer. Our Argon2 + JWT + HttpOnly refresh cookie auth remains in FastAPI; Supabase Auth and PostgREST Data API are **not** used in Release 1 unless explicitly approved later.
- **RLS defense-in-depth rule:** Because Supabase exposes the `public` schema to PostgREST by default, **every Alembic migration that creates a table in `public` must enable Row Level Security** (`ALTER TABLE public.<table_name> ENABLE ROW LEVEL SECURITY;`) with no `anon` or `authenticated` policies. This blocks all direct PostgREST access while allowing the FastAPI backend's Postgres role to operate normally.
- **Advisors check:** After schema changes applied to Supabase, run Supabase security advisors (`get_advisors`) and confirm 0 errors/warnings.

## Consequences

- Developers do not need local Docker running to test against live PostgreSQL, while offline Docker Compose remains supported.
- Credentials stay strictly in `.env` (or deployment environment variables) and use SSL (`?sslmode=require`).
- Future consideration of Supabase Storage (Phases 2/4) remains behind our `StorageProvider` abstraction and explicit approval gate.
