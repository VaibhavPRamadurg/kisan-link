# Kisan Link — Phase 6 PRD: Logistics & Shared-Delivery Feasibility

**Status:** Implemented & Verified (Phase 6.1 – 6.4)  
**Repository:** `VaibhavPRamadurg/kisan-link`  
**Stack:** React + Vite + TypeScript + Tailwind CSS | FastAPI + SQLAlchemy 2.x + Alembic | PostgreSQL (Supabase `nmucyyizyzcjnoawcqat`, `ap-south-1`, ADR 0004)

---

## 1. Objective

Deliver a transparent, rule-based **Logistics & Shared-Delivery Feasibility** workflow across all three Release 1 roles (`admin`, `consumer`, `farmer`):

- **Administrators** register geographic service areas, schedule shared-delivery batches with explicit delivery windows, weight/order capacity limits, and handling modes, dry-run or execute feasibility-checked order assignments, unassign orders to rebalance loads, and advance batch dispatch/completion/cancellation with full `AuditEvent` trails.
- **Consumers & Farmers** view honest, role-scoped delivery tracking statuses (`Unavailable`, `Not yet assigned`, `Assigned`, `Dispatched`, `Delivered`, `Failed`, `Cancelled`) showing route labels and delivery windows only after an eligible batch assignment is confirmed.
- **Truthfulness Guarantee:** Zero opaque "optimized" claims; incompatible orders are rejected with plain-language reasons, and no external maps/routing/courier API is connected without separate explicit approval.

---

## 2. Delivered Vertical Slices & GitHub Traceability

| Slice | GitHub Issue | Commit | Scope Delivered |
| --- | :---: | :---: | --- |
| **6.1** | `#17` (Closed) | `4fc6227` | `service_areas`, `delivery_batches`, `delivery_assignments` models; `0007_logistics_delivery` Alembic migration with PostgreSQL `CHECK` constraints & Supabase RLS; transparent 6-rule `eligibility.py`; `state_machine.py`; schema & eligibility Pytest suite |
| **6.2** | `#18` (Closed) | `0670818` | Admin-only `/api/v1/admin/logistics/*` service areas, batches, eligibility dry-run, transactional assignment, unassignment, and batch status cascade + role-scoped `GET /api/v1/orders/{id}/delivery` + full API Pytest suite |
| **6.3** | `#19` (Closed) | `947dedd` | `AdminLogisticsSection` in `/admin` (service areas, batches, assignment with live rejection reasons, unassign, status progression) and `OrderDeliveryStatusBadge` wired into Consumer & Farmer order cards |
| **6.4** | `#20` (Closed) | `cc37d21` | `docs/shared-delivery-feasibility.md`, Playwright E2E spec (`frontend/e2e/shared-delivery-logistics.spec.ts`), full backend/frontend/Supabase verification, and Phase 6 PRD |

---

## 3. Roles & Access Control Matrix (Phase 6)

| Capability | Consumer | Farmer | Admin | Anonymous |
| --- | :---: | :---: | :---: | :---: |
| Manage service areas & delivery batches (`/api/v1/admin/logistics/*`) | `403` | `403` | Yes (audited) | `401` |
| Check eligibility / assign / unassign orders | `403` | `403` | Yes (audited) | `401` |
| View order delivery status (`GET /api/v1/orders/{id}/delivery`) | Own orders (`404` other) | Orders with own lines (`404` other) | All | `401` |

---

## 4. Functional Requirements, Contracts & Invariants

### 4.1 Data Model & Supabase PostgreSQL (ADR 0004)
Implemented in Alembic migration `0007_logistics_delivery` and synced to Supabase PostgreSQL (`nmucyyizyzcjnoawcqat`):

- `service_areas` — UUID PK, unique `slug`, `name`, `district`, `state`, `postal_prefixes` (`JSONB`), `is_active`, UTC timestamps.
- `delivery_batches` — UUID PK, `service_area_id` FK, unique `batch_code`, `route_label`, `window_start_at`, `window_end_at` (`CHECK window_end_at > window_start_at`), `max_weight_kg > 0`, `0 <= reserved_weight_kg <= max_weight_kg`, `max_orders > 0`, `0 <= assigned_orders_count <= max_orders`, `handling_mode` (`ambient`, `chilled`, `fragile`), `status` (`planned`, `assigned`, `dispatched`, `completed`, `cancelled`), `created_by_user_id`.
- `delivery_assignments` — UUID PK, unique `order_id` FK (assignment lock preventing double-batching), nullable `batch_id` FK, `status` (`requested`, `eligible`, `assigned`, `dispatched`, `delivered`, `failed`, `unavailable`, `cancelled`), `estimated_weight_kg > 0`, `handling_requirement`, optional requested window (`CHECK end > start`), `eligibility_reasons` (`JSONB`), `assigned_by_user_id`, `status_notes`.
- **Supabase RLS Defense-in-Depth:** Row Level Security is enabled on all 3 new `public` tables with no `anon`/`authenticated` PostgREST policies (21/21 `public` tables locked down).

### 4.2 Transparent 6-Rule Feasibility Engine (`eligibility.py`)
Every assignment dry-run and commit checks:
1. **Order state:** `confirmed`, `preparing`, or `ready_for_pickup_or_delivery` only.
2. **Service area match:** Active area matching `state`, `district`, and optional `postal_prefixes`.
3. **Time-window overlap:** Order's requested window (if set) must overlap the batch window.
4. **Capacity bounds:** Both `reserved_weight_kg + estimated_weight_kg <= max_weight_kg` and `assigned_orders_count + 1 <= max_orders` (locked with `SELECT ... FOR UPDATE` on PostgreSQL).
5. **Handling compatibility:** `chilled` → `chilled` batch only; `fragile` → `fragile` batch only; `ambient` → `ambient` or `fragile` batch.
6. **Batch status & assignment lock:** Batch must be `planned` or `assigned`, and order cannot already hold an active assignment to another batch.

### 4.3 API Contract Summary

| Method | Path | Auth | Behavior |
| --- | --- | --- | --- |
| `POST` / `GET` | `/api/v1/admin/logistics/service-areas` | Admin | Register and list service areas (audited) |
| `POST` / `GET` | `/api/v1/admin/logistics/batches` | Admin | Schedule and list shared-delivery batches (audited) |
| `POST` | `/api/v1/admin/logistics/batches/{id}/check-order` | Admin | Dry-run 6-rule feasibility check |
| `POST` | `/api/v1/admin/logistics/batches/{id}/assign` | Admin | Transactional assignment (`409` with plain-language reasons if ineligible, audited) |
| `POST` | `/api/v1/admin/logistics/batches/{id}/status` | Admin | Advance batch (`dispatched`, `completed`, `cancelled`), cascading to assignments (audited) |
| `POST` | `/api/v1/admin/logistics/assignments/{id}/unassign` | Admin | Audited unassignment releasing batch capacity |
| `GET` | `/api/v1/orders/{id}/delivery` | Consumer / Farmer / Admin | Honest, role-scoped delivery status without false certainty |

---

## 5. Verification Summary

- `ruff check .` & `ruff format --check .`: **PASS** (94 files formatted)
- `mypy app`: **PASS** (0 issues across 65 source files)
- `pytest -v -k "not test_health_reports_live_database_status"`: **90/90 PASS** (including `test_logistics_schema_and_eligibility.py` and `test_logistics_api.py`)
- `make frontend-check` (Oxlint, `tsc -b`, Vite build): **PASS** (0 warnings, 0 errors across 57 files)
- `npx playwright test --list`: **PASS** (6 specs discovered across Phases 1–6)
- **Supabase Security Advisors (`nmucyyizyzcjnoawcqat`):** **0 errors, 0 warnings** (RLS enabled on all 21 `public` tables)

---

## 6. Known Limitations & Approval Gate

- **No external maps, routing optimizer, or delivery partner is connected.** Any prospective third-party routing/maps/courier integration requires separate explicit approval per `docs/shared-delivery-feasibility.md` § 4.
- Live browser execution of Playwright specs and `test_health_reports_live_database_status` await a local `.env` with `DATABASE_URL` and running local dev servers.
- **Next Phase Gate:** Explicit user approval is required before starting **Phase 7 — Notifications, Administration, and Analytics**.
