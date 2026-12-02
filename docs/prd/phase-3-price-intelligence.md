# Kisan Link — Phase 3 PRD: Price Intelligence with Provenance

**Status:** Implemented & Verified (Phase 3.1 – 3.4)  
**Repository:** `VaibhavPRamadurg/kisan-link`  
**Stack:** React + Vite + TypeScript + Tailwind CSS | FastAPI + SQLAlchemy 2.x + Alembic | PostgreSQL (Supabase `nmucyyizyzcjnoawcqat`, `ap-south-1`, ADR 0004)

---

## 1. Objective

Deliver a truthful, provenance-backed **Price Intelligence** capability across all three Release 1 roles (`farmer`, `consumer`, `admin`):

- **Administrators** register market price sources and append market observations or clearly labelled estimates/demo entries with mandatory provenance and immutable `audit_events` trails.
- **Farmers & Consumers** inspect market prices and produce-level price summaries where every displayed figure clearly states its verification status (`Verified market price`, `Unverified report`, `Estimated (not verified)`, or `Demo sample`), freshness (`Fresh`, `Stale`, or `Unavailable`), source, market/location, observed timestamp, currency, and unit.
- **Truthfulness Guarantee:** Missing or stale data produces an honest `Unavailable` or `Stale` state rather than a fabricated number, estimates never overwrite verified observations, and no external/paid market data feed is connected without explicit approval.

---

## 2. Delivered Vertical Slices & GitHub Traceability

| Slice | GitHub Issue | Commit | Scope Delivered |
| --- | :---: | :---: | --- |
| **3.1** | `#5` (Closed) | `7ed2013` | `price_sources` & `price_observations` SQLAlchemy 2.x models, `0004_price_intelligence` Alembic migration with PostgreSQL `CHECK` constraints + Supabase RLS, exact `Decimal` unit normalization (`units.py`), freshness calculator (`freshness.py`), and schema/unit Pytest suite |
| **3.2** | `#6` (Closed) | `5451f80` | Admin-only `/api/v1/admin/price-sources` & `/api/v1/admin/price-observations` with truthfulness guards and `AuditEvent` logging, non-production `seed_demo_prices` in `seed_dev.py`, Admin Price Ingestion UI in `/admin`, and RBAC/audit Pytest suite |
| **3.3** | `#7` (Closed) | `cd9c47a` | Cursor-paginated `GET /api/v1/prices`, provenance-separated `GET /api/v1/prices/products/{id}/summary`, explicit `PriceEstimator` / `record_price_estimate` interface, Farmer & Consumer `MarketPricesSection`, `ListingPriceContext` on `/listings/:listingId`, and public read Pytest suite |
| **3.4** | `#8` (Closed) | `043a434` | `docs/pricing-provenance-policy.md`, Playwright E2E spec (`frontend/e2e/price-intelligence.spec.ts`), full backend/frontend/Supabase verification, and Phase 3 PRD |

---

## 3. Roles & Access Control Matrix (Phase 3)

| Capability | Farmer | Consumer | Admin | Anonymous |
| --- | :---: | :---: | :---: | :---: |
| Browse market price observations (`GET /api/v1/prices`) | Yes | Yes | Yes | Yes |
| Read produce price summary (`GET /api/v1/prices/products/{id}/summary`) | Yes | Yes | Yes | Yes |
| Register price source (`POST /api/v1/admin/price-sources`) | `403` | `403` | Yes (audited) | `401` |
| List registered price sources (`GET /api/v1/admin/price-sources`) | `403` | `403` | Yes | `401` |
| Ingest price observation (`POST /api/v1/admin/price-observations`) | `403` | `403` | Yes (audited) | `401` |

---

## 4. Functional Requirements, Contracts & Invariants

### 4.1 Data Model & Supabase PostgreSQL (ADR 0004)
Implemented in Alembic migration `0004_price_intelligence` and synced to Supabase PostgreSQL (`nmucyyizyzcjnoawcqat`):

- `price_sources` — UUID PK, unique `slug`, `name`, `source_kind` (`verified_observed`, `manual`, `estimated`, `demo`), `description`, `attribution_url`, `default_stale_after_hours` (`CHECK > 0`, default `48`), `is_active`, `created_by_user_id` FK (`users.id`, `ON DELETE SET NULL`), UTC timestamps.
- `price_observations` — append-only UUID PK, `product_id` FK (`products.id`, `ON DELETE RESTRICT`), `source_id` FK (`price_sources.id`, `ON DELETE RESTRICT`), `verification_status` (`verified`, `unverified`, `estimated`, `demo`), `price_minor` (`CHECK > 0`), `currency` (`CHECK length = 3`, default `INR`), `unit` (`ProduceUnit`), `market_name`, `district`, `state`, `observed_at` (UTC), `stale_after_hours` (`CHECK > 0`, default `48`), estimate provenance columns (`estimate_method`, `estimate_version`, `confidence_score` `Numeric(4,3)` in `[0,1]`, `input_summary` `JSONB`), `notes`, `recorded_by_user_id`, `created_at`, plus composite indexes for product/time, product/status/time, and location/time queries.
- **Database Estimate Provenance Constraint:** `ck_price_observations_estimate_requires_provenance` enforces that whenever `verification_status = 'estimated'`, all four estimate provenance columns (`estimate_method`, `estimate_version`, `confidence_score`, `input_summary`) are non-null.
- **Supabase RLS Defense-in-Depth:** Row Level Security is enabled on `public.price_sources` and `public.price_observations` with no `anon`/`authenticated` PostgREST policies (11/11 `public` tables locked down).

### 4.2 Domain Invariants
- **Money & exact unit normalization:** Integer minor units (`price_minor > 0`) + ISO-4217 currency. Exact `Decimal` conversions across weight units (`g` ↔ `kg` ↔ `quintal`); incompatible units (`bunch`, `piece`, `crate` vs. weight) never guess and return `display_price_minor = null` (or raise `UnitConversionError` directly). Original `price_minor` and `unit` are always preserved alongside normalized values.
- **Truthfulness compatibility:** `demo` sources may only record `demo` observations, and `estimated` sources may only record `estimated` observations (`422` otherwise). Future `observed_at` timestamps (>5 minutes ahead) are rejected (`422`).
- **Append-only non-overwrite:** Estimates are stored as separate rows and surfaced in `latest_estimate`, never replacing `latest_verified`.
- **Freshness & honest unavailable:** Default `48h` staleness threshold (overridable per source/observation). Missing observations return `overall_status = "unavailable"` with plain-language `availability_note`.
- **Auditability:** Every admin price-source creation (`price_source.created`) and price-observation ingestion (`price_observation.created`) writes an immutable `AuditEvent`.

### 4.3 API Contract Summary

| Method | Path | Auth | Behavior |
| --- | --- | --- | --- |
| `POST` | `/api/v1/admin/price-sources` | Admin | Register a price source (`201`, `409` on duplicate slug, audited) |
| `GET` | `/api/v1/admin/price-sources` | Admin | List registered price sources (optional `active_only`) |
| `POST` | `/api/v1/admin/price-observations` | Admin | Append a provenance-backed observation or estimate (`201`, audited) |
| `GET` | `/api/v1/prices` | Public | Cursor-paginated observations (`product_id`, `market_name`, `district`, `state`, `verification_status`, `display_unit`, `limit`, `cursor`) |
| `GET` | `/api/v1/prices/products/{product_id}/summary` | Public | Separated `latest_verified`, `latest_estimate`, `latest_unverified_or_demo`, `overall_status`, and `availability_note` |

### 4.4 Frontend Experience (`frontend/src/features/pricing/`)
- **Admin Workspace (`/admin` — `AdminPricingSection.tsx`):** Accessible forms to register price sources and record market observations (with conditional required estimate provenance fields when `estimated` is selected) and immediate session confirmation list.
- **Farmer & Consumer Workspaces (`/farmer`, `/consumer` — `MarketPricesSection.tsx`):** Filterable market price browser (produce item, status, weight-unit comparison), produce summary panel separating verified vs. estimated vs. demo/unverified vs. unavailable states, and cursor "Load more".
- **Listing Detail (`/listings/:listingId` — `ListingPriceContext.tsx`):** Displays market price context normalized to the listing's unit (when convertible) or an honest unavailable notice.
- **Provenance Card (`PriceObservationCard.tsx`):** Always renders status badge, freshness badge + age, source name, market/location, observed timestamp, currency, unit, and estimate provenance in plain text.

### 4.5 Policy Docs, Seeding & E2E Tooling
- `docs/pricing-provenance-policy.md`: Source verification tiers, stale-data thresholds, unit normalization, and external market feed approval gate.
- `backend/app/scripts/seed_dev.py`: Idempotent `seed_demo_prices` refusing `APP_ENV=production` and seeding only `demo` and `estimated` sample rows (never fake `verified` quotes).
- `frontend/e2e/price-intelligence.spec.ts`: Playwright E2E spec verifying admin ingestion of verified + estimated prices, consumer/farmer provenance inspection, and honest unavailable state.

---

## 5. Verification Summary

- `ruff check .` & `ruff format --check .`: **PASS** (58 files formatted)
- `mypy app`: **PASS** (0 issues across 38 source files)
- `pytest -v -k "not test_health_reports_live_database_status"`: **69/69 PASS** (including `test_pricing_schema.py`, `test_admin_pricing.py`, and `test_public_pricing.py`)
- `make frontend-check` (Oxlint, `tsc -b`, Vite build): **PASS** (0 warnings, 0 errors across 40 files)
- `npx playwright test --list`: **PASS** (3 specs discovered across Phases 1–3)
- **Supabase Security Advisors (`nmucyyizyzcjnoawcqat`):** **0 errors, 0 warnings** (RLS enabled on all 11 `public` tables)

---

## 6. Known Limitations & Approval Gate

- **No external or paid market data feed is connected.** Connecting any external feed requires separate explicit approval per `docs/pricing-provenance-policy.md` § 7.
- Live browser execution of Playwright specs and `test_health_reports_live_database_status` await a local `.env` with `DATABASE_URL` and running local dev servers.
- **Next Phase Gate:** Explicit user approval is required before starting **Phase 4 — Crop Identification Foundation**.
