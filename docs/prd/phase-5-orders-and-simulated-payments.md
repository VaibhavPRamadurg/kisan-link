# Kisan Link — Phase 5 PRD: Cart, Orders & Simulated Payments

**Status:** Implemented & Verified (Phase 5.1 – 5.4)  
**Repository:** `VaibhavPRamadurg/kisan-link`  
**Stack:** React + Vite + TypeScript + Tailwind CSS | FastAPI + SQLAlchemy 2.x + Alembic | PostgreSQL (Supabase `nmucyyizyzcjnoawcqat`, `ap-south-1`, ADR 0004)

---

## 1. Objective

Deliver an end-to-end, transactional **Cart, Checkout, Order Lifecycle & Clearly Labelled Simulated Payments** workflow across all three Release 1 roles (`consumer`, `farmer`, `admin`):

- **Consumers** add eligible produce listings to a persistent cart, check out transactionally with an idempotency key and saved delivery address, complete clearly labelled simulated payments (or test simulated failures), inspect simulated receipts (`SIM-RCPT-...`), and cancel eligible orders.
- **Farmers** view incoming orders scoped strictly to their own produce lines and advance fulfillment (`confirmed` → `preparing` → `ready_for_pickup_or_delivery` → `completed`).
- **Administrators** oversee all orders by status and perform audited operational cancellations with mandatory reasons and atomic restock.
- **Truthfulness & Safety Guarantee:** All payments are strictly simulated (`is_simulated = true` at DB and API levels), no real money moves, and zero card/UPI/bank credentials are accepted or stored.

---

## 2. Delivered Vertical Slices & GitHub Traceability

| Slice | GitHub Issue | Commit | Scope Delivered |
| --- | :---: | :---: | --- |
| **5.1** | `#13` (Closed) | `19b1fff` | `carts`, `cart_items`, `orders`, `order_lines`, `simulated_payment_intents`, `simulated_payment_attempts` models; `0006_orders_and_payments` Alembic migration with PostgreSQL `CHECK` constraints & Supabase RLS; pure `orders/state_machine.py` & `payments/state_machine.py`; schema/rounding/transition Pytest suite |
| **5.2** | `#14` (Closed) | `c625c0a` | Consumer `/api/v1/cart` CRUD, transactional idempotent `POST /api/v1/orders/checkout` with atomic stock reservation & immutable snapshots, `/api/v1/payments/simulated/{id}/confirm` (`extra="forbid"`) & `/receipt`, role-scoped `/api/v1/orders` lifecycle/cancellation with atomic restock & `AuditEvent`, and full API Pytest suite |
| **5.3** | `#15` (Closed) | `468edab` | Add-to-cart on `/listings/:listingId`, `ConsumerOrdersSection` in `/consumer` (cart, checkout, simulated payment actions & receipt viewer), `FarmerOrdersSection` in `/farmer`, and `AdminOrdersSection` in `/admin` |
| **5.4** | `#16` (Closed) | `13b6093` | `docs/orders-and-simulated-payments.md` (Mermaid state diagrams, restock/idempotency/retention policy, real-gateway gate), Playwright E2E spec (`frontend/e2e/orders-and-simulated-payments.spec.ts`), full verification, and Phase 5 PRD |

---

## 3. Roles & Access Control Matrix (Phase 5)

| Capability | Consumer | Farmer | Admin | Anonymous |
| --- | :---: | :---: | :---: | :---: |
| Manage own cart (`/api/v1/cart*`) | Yes | `403` | `403` | `401` |
| Transactional checkout (`POST /api/v1/orders/checkout`) | Yes | `403` | `403` | `401` |
| Confirm simulated payment & view receipt (`/api/v1/payments/simulated/*`) | Own only (`404` other) | `403` | All | `401` |
| List & view orders (`/api/v1/orders*`) | Own only | Own lines only | All | `401` |
| Advance fulfillment (`POST /api/v1/orders/{id}/transition`) | `403` | Own orders | All | `401` |
| Cancel order (`POST /api/v1/orders/{id}/cancel`) | Own (before prep) | `403` | Any non-terminal (audited) | `401` |

---

## 4. Functional Requirements, Contracts & Invariants

### 4.1 Data Model & Supabase PostgreSQL (ADR 0004)
Implemented in Alembic migration `0006_orders_and_payments` and synced to Supabase PostgreSQL (`nmucyyizyzcjnoawcqat`):

- `carts` & `cart_items` — 1 cart per consumer, unique `(cart_id, listing_id)`, `CHECK quantity > 0`.
- `orders` — UUID PK, `consumer_id`, unique `(consumer_id, idempotency_key)`, `status` (`CHECK` against `OrderStatus`), `currency` (`INR`), `subtotal_minor > 0`, `total_minor > 0`, immutable `delivery_address_snapshot` (`JSONB`), cancellation metadata, UTC timestamps.
- `order_lines` — immutable snapshots (`listing_title_snapshot`, `product_name_snapshot`, `unit_snapshot`, `unit_price_minor_snapshot > 0`, `quantity > 0`, `line_total_minor > 0`, `farmer_id`, `product_id`, `listing_id`).
- `simulated_payment_intents` & `simulated_payment_attempts` — `CHECK is_simulated = true`, `amount_minor > 0`, valid `SimulatedPaymentStatus`, unique `receipt_code` (`SIM-RCPT-...`), explicit `disclaimer_text`, and **zero** payment instrument columns.
- **Supabase RLS Defense-in-Depth:** Row Level Security is enabled on all 6 new `public` tables with no `anon`/`authenticated` PostgREST policies (18/18 `public` tables locked down).

### 4.2 Domain Invariants
- **Transactional overselling prevention & idempotency:** Checkout locks `ListingInventory` rows in deterministic `listing_id` order (`SELECT ... FOR UPDATE` on PostgreSQL), verifies eligibility & `available_quantity >= qty`, reserves stock (`available -= qty`, `reserved += qty`), creates immutable snapshots + simulated payment intent, and clears cart in one transaction. Repeating `(consumer_id, idempotency_key)` returns the original order safely.
- **Exact money arithmetic:** `compute_line_total_minor` uses `Decimal` with `ROUND_HALF_UP` into strictly positive integer minor units.
- **Strict credential rejection:** `SimulatedPaymentConfirmRequest` sets `ConfigDict(extra="forbid")`, rejecting any card/UPI/bank fields with `422`.
- **Reconciliation-safe state machines:** Terminal orders (`completed`, `cancelled`) and terminal/succeeded simulated payments cannot silently revert (`409`).
- **Atomic restock & auditability:** Cancellations release/restore stock, mark simulated payments `simulated_cancelled` or `simulated_refunded`, and write immutable `AuditEvent` records (`order.created`, `simulated_payment.confirmed`, `order.status_transitioned`, `order.cancelled`).

### 4.3 API Contract Summary

| Method | Path | Auth | Behavior |
| --- | --- | --- | --- |
| `GET` / `POST` / `PATCH` / `DELETE` | `/api/v1/cart*` | Consumer | Manage active cart with live eligibility & stock validation |
| `POST` | `/api/v1/orders/checkout` | Consumer | Atomic, idempotent checkout (`201`, reserves stock, creates `simulated_pending` intent) |
| `GET` | `/api/v1/orders` & `/orders/{id}` | Consumer / Farmer / Admin | Role-scoped order listing & detail |
| `POST` | `/api/v1/orders/{id}/transition` | Farmer / Admin | Authorized fulfillment transition (`preparing` → `ready_for_pickup_or_delivery` → `completed`) |
| `POST` | `/api/v1/orders/{id}/cancel` | Consumer / Admin | Atomic cancellation, inventory restock, and simulated cancel/refund |
| `POST` | `/api/v1/payments/simulated/{intent_id}/confirm` | Consumer / Admin | Simulate `succeed` (commits reserved stock, confirms order, issues `SIM-RCPT-...`) or `fail` |
| `GET` | `/api/v1/payments/simulated/{intent_id}/receipt` | Consumer / Admin | Clearly labelled simulated receipt and attempt log |

---

## 5. Verification Summary

- `ruff check .` & `ruff format --check .`: **PASS** (84 files formatted)
- `mypy app`: **PASS** (0 issues across 58 source files)
- `pytest -v -k "not test_health_reports_live_database_status"`: **84/84 PASS** (including `test_orders_payments_schema.py` and `test_orders_and_payments_api.py`)
- `make frontend-check` (Oxlint, `tsc -b`, Vite build): **PASS** (0 warnings, 0 errors across 51 files)
- `npx playwright test --list`: **PASS** (5 specs discovered across Phases 1–5)
- **Supabase Security Advisors (`nmucyyizyzcjnoawcqat`):** **0 errors, 0 warnings** (RLS enabled on all 18 `public` tables)

---

## 6. Known Limitations & Approval Gate

- **Simulated payments only:** No real payment gateway is connected. Any real payment integration requires a separate approved security & compliance phase per `docs/orders-and-simulated-payments.md` § 5.
- Live browser execution of Playwright specs and `test_health_reports_live_database_status` await a local `.env` with `DATABASE_URL` and running local dev servers.
- **Next Phase Gate:** Explicit user approval is required before starting **Phase 6 — Logistics and Shared-Delivery Feasibility**.
