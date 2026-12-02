# Kisan Link — Phase 2 PRD: Produce Catalog & Farmer Listing Lifecycle

**Status:** Implemented & Verified (Phase 2.1 – 2.4)  
**Repository:** `VaibhavPRamadurg/kisan-link`  
**Stack:** React + Vite + TypeScript + Tailwind CSS | FastAPI + SQLAlchemy 2.x + Alembic | PostgreSQL (Supabase `nmucyyizyzcjnoawcqat`, `ap-south-1`, ADR 0004)

---

## 1. Objective

Deliver a trustworthy, end-to-end produce catalog and farmer listing lifecycle across all three Release 1 roles (`farmer`, `consumer`, `admin`):

- **Farmers** create, edit, update stock, pause, resume, and archive their own produce listings with explicit units and integer minor-unit pricing.
- **Consumers** discover, filter, sort, and inspect only admin-approved, available, in-stock listings without ever seeing private farmer contact data or exact farm coordinates.
- **Administrators** review and moderate listings (`approve`, `reject`, `pause_by_admin`) with mandatory reasons on negative actions and immutable `audit_events` records.

---

## 2. Delivered Vertical Slices & GitHub Traceability

| Slice | GitHub Issue | Commit | Scope Delivered |
| --- | :---: | :---: | --- |
| **2.1** | `#1` (Closed) | `cd9f936` | `products`, `listings`, `listing_inventory` SQLAlchemy 2.x models, `0003_products_and_listings` Alembic migration with PostgreSQL `CHECK` constraints + Supabase RLS, `GET /api/v1/products`, idempotent `seed_demo_products` |
| **2.2** | `#2` (Closed) | `be19e9f` | Owner-scoped `/api/v1/farmer/listings` CRUD + `/pause` & `/resume`, shared keyset cursor pagination (`app/core/pagination.py`), `AuditEvent` logging, and Farmer Listings UI in `/farmer` |
| **2.3** | `#3` (Closed) | `1e4bb68` | Eligible-only `GET /api/v1/listings` & `GET /api/v1/listings/{listing_id}` with cursor pagination, filters, validated sorting, strict farmer PII redaction, Consumer browse UI in `/consumer`, and `/listings/:listingId` read-only detail page |
| **2.4** | `#4` (Closed) | `e7edc35` | Admin-only `GET /api/v1/admin/listings` & `POST /api/v1/admin/listings/{listing_id}/moderate`, basic Admin Moderation Queue in `/admin`, Playwright E2E spec (`frontend/e2e/listings-lifecycle.spec.ts`), and Phase 2 PRD |

---

## 3. Roles & Access Control Matrix (Phase 2)

| Capability | Farmer | Consumer | Admin | Anonymous |
| --- | :---: | :---: | :---: | :---: |
| Read active produce taxonomy (`GET /api/v1/products`) | Yes | Yes | Yes | Yes |
| Browse eligible public listings (`GET /api/v1/listings`, `/{id}`) | Yes | Yes | Yes | Yes |
| Create / list / edit / pause / resume own listings (`/farmer/listings`) | Yes | `403` | `403` | `401` |
| Read / edit / pause another farmer's listing | `404` | `403` | `403` | `401` |
| View moderation queue (`GET /api/v1/admin/listings`) | `403` | `403` | Yes | `401` |
| Moderate any listing (`POST /api/v1/admin/listings/{id}/moderate`) | `403` | `403` | Yes (audited) | `401` |

---

## 4. Functional Requirements, Contracts & Invariants

### 4.1 Data Model & Supabase PostgreSQL (ADR 0004)
Implemented in Alembic migration `0003_products_and_listings` and synced to Supabase PostgreSQL (`nmucyyizyzcjnoawcqat`):

- `products` — UUID PK, unique `slug`, `name`, `category`, `default_unit` (`CHECK` against `ProduceUnit`), `is_active`, UTC timestamps.
- `listings` — UUID PK, `farmer_id` FK (`users.id`, `ON DELETE RESTRICT`), `product_id` FK (`products.id`, `ON DELETE RESTRICT`), `title`, `description`, `price_minor` (`CHECK > 0`), `currency` (`CHECK length = 3`, default `INR`), `unit` (`kg`, `g`, `quintal`, `bunch`, `piece`, `crate`), `quality_grade`, `harvest_date`, `availability_status` (`draft`, `available`, `paused`, `sold_out`, `archived`), `moderation_status` (`pending_review`, `approved`, `rejected`, `paused_by_admin`), `moderation_reason`, coarse `location_label`, provider-agnostic `media_keys` (`JSONB`), UTC timestamps, plus composite indexes for farmer lookup, public catalog cursor pagination, and price sorting.
- `listing_inventory` — UUID PK, unique `listing_id` FK (`ON DELETE CASCADE`), `available_quantity` (`Numeric(12, 3)`, `CHECK >= 0`), `reserved_quantity` (`Numeric(12, 3)`, `CHECK >= 0`), `unit`, `updated_at`.
- **Supabase RLS Defense-in-Depth:** Row Level Security is enabled on `public.products`, `public.listings`, and `public.listing_inventory` with no `anon`/`authenticated` PostgREST policies (9/9 `public` tables locked down).

### 4.2 Domain Invariants
- **Money & units:** Integer minor units (`price_minor > 0`) + ISO-4217 currency (`INR` paise). Frontend converts decimal INR strings to integer paise without floating-point rounding drift (`parseMajorToMinor`).
- **Non-negative stock:** `available_quantity >= 0` and `reserved_quantity >= 0` enforced at both Pydantic and PostgreSQL `CHECK` constraint levels.
- **Moderation default & auditability:** Every new farmer listing starts in `pending_review`. Farmers cannot alter `moderation_status` or `moderation_reason`. Every create, update, pause, resume, and admin moderation action writes an `AuditEvent`.
- **Archived immutability:** Archived listings cannot be edited or moderated (`409 conflict`).
- **Consumer visibility gate:** `GET /api/v1/listings` and `GET /api/v1/listings/{id}` return **only** rows where `moderation_status == 'approved'`, `availability_status == 'available'`, `available_quantity > 0`, and `product.is_active == True`.
- **Privacy invariant:** Consumer endpoints expose only `farmer_display_name` (farm name or display name) and coarse `location_label`. Farmer email, phone, street address, and exact WGS84 coordinates never appear in public payloads.

### 4.3 API Contract Summary

| Method | Path | Auth | Behavior |
| --- | --- | --- | --- |
| `GET` | `/api/v1/products` | Public | Active produce taxonomy (optional `category` filter) |
| `POST` | `/api/v1/farmer/listings` | Farmer | Create listing + initial inventory atomically (`201`, starts `pending_review`) |
| `GET` | `/api/v1/farmer/listings` | Farmer | Cursor-paginated owner listings (`limit`, `cursor`, `availability_status`, `moderation_status`) |
| `GET` | `/api/v1/farmer/listings/{id}` | Farmer | Owner detail (`404` for other farmers) |
| `PATCH` | `/api/v1/farmer/listings/{id}` | Farmer | Partial owner update + atomic inventory/unit sync (`409` if archived) |
| `POST` | `/api/v1/farmer/listings/{id}/pause` | Farmer | Pause `available`/`draft` listing (`409` otherwise) |
| `POST` | `/api/v1/farmer/listings/{id}/resume` | Farmer | Resume `paused`/`draft` listing (`409` otherwise) |
| `GET` | `/api/v1/listings` | Public | Eligible-only catalog (`limit`, `cursor`, `product_id`, `category`, `unit`, `min_price_minor`, `max_price_minor`, `q`, `sort`) |
| `GET` | `/api/v1/listings/{id}` | Public | Consumer-safe detail (`404` if hidden/ineligible) |
| `GET` | `/api/v1/admin/listings` | Admin | Cursor-paginated moderation queue |
| `POST` | `/api/v1/admin/listings/{id}/moderate` | Admin | Audited `approve` / `reject` / `pause_by_admin` (`422` if reason missing on reject/pause) |

### 4.4 Frontend Experience (`frontend/src/features/listings/`)
- **Farmer Workspace (`/farmer` — `FarmerListingsSection.tsx`):** Create/Edit listing form with produce taxonomy selector, INR price-to-paise validation, explicit unit & decimal quantity, coarse location privacy note, Pause/Resume/Archive actions, availability + moderation badges, and cursor "Load more".
- **Consumer Workspace (`/consumer` — `ConsumerCatalogSection.tsx`):** Search, category & unit filters, validated sort selector (`-created_at`, `created_at`, `price_minor`, `-price_minor`), responsive produce grid, and cursor "Load more".
- **Listing Detail (`/listings/:listingId` — `ListingDetailPage.tsx`):** Read-only produce detail with honest disclosure that checkout & simulated payments arrive in Phase 5, plus clean `404`/unavailable states.
- **Admin Workspace (`/admin` — `AdminModerationSection.tsx`):** Moderation status filter, inline required reason input for reject/pause, Approve/Reject/Pause buttons, and status announcements.

### 4.5 Dev Seeding & E2E Tooling
- `backend/app/scripts/seed_dev.py`: Idempotently seeds 10 produce taxonomy entries (`DEMO_PRODUCTS`) alongside demo accounts, strictly aborting when `APP_ENV=production`.
- `frontend/e2e/listings-lifecycle.spec.ts`: Playwright E2E spec verifying farmer create → consumer hidden while `pending_review` → admin approve → consumer visible + detail page → farmer pause → consumer hidden again.

---

## 5. Verification Summary

| Check | Result |
| --- | --- |
| Backend Ruff lint & format | **PASS** (46 files clean) |
| Backend strict `mypy app` | **PASS** (0 issues across 30 source files) |
| Backend Pytest suite | **50/50 PASS** (all Phase 1 + Phase 2 unit, schema, RBAC, ownership, privacy, pagination, moderation, and seeder tests) |
| Frontend `make frontend-check` (Oxlint, `tsc -b`, Vite build) | **PASS** (0 warnings, 0 errors across 32 files) |
| Playwright E2E discovery (`npx playwright test --list`) | **PASS** (2 specs discovered: Phase 1 + Phase 2) |
| Supabase `get_advisors(security)` | **PASS** (0 errors, 0 warnings across all 9 locked-down `public` tables) |

---

## 6. Known Limitations & Out of Scope
- **Media binary uploads** (S3/GCS/Supabase Storage) are deferred until a storage provider and retention policy are explicitly approved; `media_keys` reserves the vendor-neutral contract.
- **Live Playwright browser execution** and `test_health_reports_live_database_status` require a local `.env` with a live `DATABASE_URL` and running API + Vite dev servers.
- **Deferred to later phases:** Price intelligence with provenance (**Phase 3**), crop identification demo foundation (**Phase 4**), cart/orders/simulated payments (**Phase 5**), shared-delivery feasibility & OpenStreetMap map UI (**Phase 6**), and notifications/admin console/analytics (**Phase 7**).
