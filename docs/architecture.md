# Architecture

Kisan Link is a modular web application. Phase 0 provides the runnable skeleton and the rules later phases must follow. Product features are not implemented yet.

## Layout

```text
frontend/     React, Vite, TypeScript, Tailwind CSS
backend/      FastAPI, SQLAlchemy 2.x, Alembic
docs/         Architecture notes and ADRs
```

The frontend talks to the backend over JSON. In local development, Vite proxies `/api` to `http://127.0.0.1:8000`. PostgreSQL is the only database. Local development runs it with `docker-compose.yml`.

## Backend shape

Each future domain owns its router, Pydantic schemas, service layer, and persistence. Route handlers stay thin. Shared configuration, sessions, error mapping, and the declarative base live in `backend/app/core`.

Phase 0 has one public route, `GET /api/v1/health`. It does not authenticate.

## Domains

| Domain | Owns | Depends on |
| --- | --- | --- |
| auth | Registration, login, logout, refresh, password storage, role checks | users, shared security primitives |
| users | Profiles, contacts, addresses, role preferences | auth for the current principal |
| farmer | Farm profile and farmer workflows | users, products |
| consumer | Discovery preferences and address book | users, products |
| products | Catalog, listings, inventory, units, media, availability | users for ownership |
| crop identification | Image intake, inference contract, fallback and provenance | auth, file storage abstraction |
| price intelligence | Observations, sources, freshness, estimates | products for crop mapping |
| orders | Cart, checkout, immutable line snapshots, lifecycle | products, payments, users |
| logistics | Areas, windows, capacity, batches, eligibility | orders, users |
| payments | Simulated intents, attempts, receipts | orders |
| notifications | Preferences, templates, in-app delivery attempts | users |
| admin | Moderation, verification, audited overrides | the domain being moderated |
| analytics | Aggregate metrics and role dashboards | read models from other domains |

Domain modules may use shared primitives. They must not import another domain's private models, repositories, or helpers. Cross-domain work goes through that domain's service interface or through data that has already been snapshotted (for example an order line).

## Request path

1. FastAPI validates the request schema.
2. A dependency resolves the database session and, in later phases, the authenticated principal and role.
3. The service applies business rules inside a transaction when more than one record changes.
4. The router returns a response schema. Internal SQLAlchemy objects are not the API contract.

Expected failures use the error envelope in `docs/api-conventions.md`. Unexpected failures return `internal_error` and do not include a stack trace.

## Authorization

Role and ownership checks will be enforced on the server. Frontend route guards, added in Phase 1, are only a usability layer. The intended matrix is in `docs/role-matrix.md`. It is documentation until Phase 1 makes it executable.

## Data rules already fixed

- Public identifiers will be UUIDs.
- Timestamps are stored as timezone-aware UTC.
- Money is integer minor units plus an ISO currency code. Binary floats are not used for money.
- Produce quantities carry an explicit unit.
- Schema changes go through Alembic, one intentional migration at a time. The baseline revision creates no application tables.

The conceptual model is in `docs/erd.md`. No domain tables exist yet.

## What this build does not do

There is no crop model, market feed, payment gateway, messaging provider, or deployment. Health can report that PostgreSQL is unreachable. That state means the database is down, not that a product feature succeeded.
