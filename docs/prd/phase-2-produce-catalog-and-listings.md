# Kisan Link — Phase 2 PRD: Produce Catalog & Farmer Listing Lifecycle

**Status:** Complete (ready for Phase 2 → Phase 3 Approval Gate)  
**Repository:** `VaibhavPRamadurg/kisan-link`  
**Database:** Supabase Managed PostgreSQL (`nmucyyizyzcjnoawcqat`, `ap-south-1`, ADR 0004)

---

## 1. Objective

Deliver a trustworthy, end-to-end produce catalog and farmer listing lifecycle across all three roles:

- **Farmers** create, edit, update stock, pause, resume, and archive their own produce listings with explicit units and integer minor-unit pricing.
- **Consumers** discover, filter, sort, and inspect only admin-approved, available, in-stock listings without ever seeing private farmer contact data or exact farm coordinates.
- **Administrators** review and moderate listings (`approve`, `reject`, `pause_by_admin`) with mandatory reasons on negative actions and immutable `audit_events` records.

---

## 2. Implemented Scope (Vertical Slices 2.1 – 2.4)

| Slice | GitHub Issue | Summary |
| --- | --- | --- |
| **2.1** | `#1` | `products`, `listings`, `listing_inventory` SQLAlchemy 2.x models, `0003_products_and_listings` Alembic migration with PostgreSQL `CHECK` constraints + Supabase RLS, `GET /api/v1/products`, and idempotent `seed_demo_products` |
| **2.2** | `#2` | Owner-scoped `/api/v1/farmer/listings` CRUD + `/pause` & `/resume`, shared keyset pagination (`app/core/pagination.py`), `AuditEvent` logging, and Farmer Listings UI in `/farmer` |
| **2.3** | `#3` | Eligible-only `GET /api/v1/listings` & `GET /api/v1/listings/{listing_id}` with cursor pagination, filters, validated sorting, strict farmer PII redaction, Consumer browse UI in `/consumer`, and `/listings/:listingId` read-only detail page |
| **2.4** | `#4` | Admin-only `GET /api/v1/admin/listings` & `POST /api/v1/admin/listings/{listing_id}/moderate`, basic Admin Moderation Queue in `/admin`, Playwright E2E spec (`frontend/e2e/listings-lifecycle.spec.ts`), and Phase 2 PRD |

---

## 3. Data Model & Domain Invariants

- **Units (`ProduceUnit`):** `kg`, `g`, `quintal`, `bunch`, `piece`, `crate` (enforced via Pydantic enum + PostgreSQL `CHECK` constraints).
- **Money:** Strictly positive integer minor units (`price_minor > 0`) + 3-letter ISO-4217 `currency` (default `INR`, paise). Frontend converts decimal INR inputs to integer paise without floating-point drift.
- **Inventory (`listing_inventory`):** `available_quantity >= 0` and `reserved_quantity >= 0` (`Numeric(12, 3)`), enforced at both Pydantic and PostgreSQL `CHECK` constraint levels.
- **Availability lifecycle:** `draft`, `available`, `paused`, `sold_out`, `archived`. Archived listings cannot be edited or moderated (`409 conflict`).
- **Moderation lifecycle:** New farmer listings always start in `pending_review`. Transitions (`approve`, `reject`, `pause_by_admin`) are admin-only, require a non-empty `reason` for `reject` and `pause_by_admin`, and write an `AuditEvent`.
- **Consumer visibility invariant:** `GET /api/v1/listings` and `GET /api/v1/listings/{listing_id}` return **only** rows where `moderation_status == 'approved'`, `availability_status == 'available'`, `available_quantity > 0`, and `product.is_active == True`.
- **Privacy invariant:** Consumer endpoints expose only `farmer_display_name` (farm name or display name) and coarse `location_label`. Farmer email, phone, street address, and exact WGS84 coordinates are never returned.
- **Media abstraction:** `listings.media_keys` (`JSONB` on Postgres) provides a vendor-neutral key list without introducing an unapproved third-party storage service.
- **Supabase RLS (ADR 0004):** RLS is enabled on `public.products`, `public.listings`, and `public.listing_inventory` with no `anon`/`authenticated` PostgREST policies.

---

## 4. API Contract Summary

| Method | Path | Auth | Behavior |
| --- | --- | --- | --- |
| `GET` | `/api/v1/products` | Public | Active produce taxonomy (optional `category` filter) |
| `POST` | `/api/v1/farmer/listings` | Farmer | Create listing + initial inventory atomically (`201`, starts `pending_review`) |
| `GET` | `/api/v1/farmer/listings` | Farmer | Cursor-paginated owner listings |
| `GET` | `/api/v1/farmer/listings/{id}` | Farmer | Owner detail (`404` for other farmers) |
| `PATCH` | `/api/v1/farmer/listings/{id}` | Farmer | Partial owner update + inventory sync (`409` if archived) |
| `POST` | `/api/v1/farmer/listings/{id}/pause` | Farmer | Pause `available`/`draft` listing (`409` otherwise) |
| `POST` | `/api/v1/farmer/listings/{id}/resume` | Farmer | Resume `paused`/`draft` listing (`409` otherwise) |
| `GET` | `/api/v1/listings` | Public | Eligible-only catalog with `limit`, `cursor`, `category`, `unit`, `product_id`, `min_price_minor`, `max_price_minor`, `q`, `sort` |
| `GET` | `/api/v1/listings/{id}` | Public | Consumer-safe detail (`404` if hidden/ineligible) |
| `GET` | `/api/v1/admin/listings` | Admin | Cursor-paginated moderation queue |
| `POST` | `/api/v1/admin/listings/{id}/moderate` | Admin | Audited `approve` / `reject` / `pause_by_admin` |

---

## 5. Known Limitations & Next Gate

- **Ordering & simulated checkout** are intentionally not built yet (Phase 5); the listing detail page explicitly states this read-only preview status.
- **Media upload storage** (S3/GCS/Supabase Storage) is deferred until a storage provider and retention policy are approved.
- **Live Playwright browser execution** and `test_health_reports_live_database_status` require a local `.env` with a live `DATABASE_URL` and running API + Vite dev servers.
- **Next Gate (Phase 2 → Phase 3):** Obtain explicit user approval before starting **Phase 3 — Price Intelligence with Provenance** (including initial market-price source policy: manual/seeded observations vs. any external feed).
