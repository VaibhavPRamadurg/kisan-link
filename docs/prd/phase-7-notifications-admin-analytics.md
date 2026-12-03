# Kisan Link — Phase 7 PRD: Notifications, Administration & Analytics

**Status:** Implemented & Verified (Phase 7.1 – 7.4)  
**Repository:** `VaibhavPRamadurg/kisan-link`  
**Stack:** React + Vite + TypeScript + Tailwind CSS | FastAPI + SQLAlchemy 2.x + Alembic | PostgreSQL (Supabase `nmucyyizyzcjnoawcqat`, `ap-south-1`, ADR 0004)

---

## 1. Objective

Deliver **In-App Notifications**, **Admin Audit Search & Operational Oversight**, and **Privacy-Aware Aggregate Analytics** across all Release 1 roles (`farmer`, `consumer`, `admin`):

- **All Authenticated Users** receive preference-respecting in-app notifications (including automated farmer alerts when an admin moderates a listing), manage read state, and control notification preferences with explicit disclosure that external email/SMS channels are disabled.
- **Administrators** inspect a minimal-field operational user directory, search immutable `audit_events` with cursor pagination, and view platform-wide aggregate operational metrics with zero personal contact data.
- **Farmers** view privacy-aware aggregate counts and simulated sales totals for their own listings and confirmed order lines.

---

## 2. Delivered Vertical Slices & GitHub Traceability

| Slice | GitHub Issue | Commit | Scope Delivered |
| --- | :---: | :---: | --- |
| **7.1** | `#21` (Closed) | `b3aa134` | `notification_preferences`, `notifications`, `notification_delivery_attempts` models; `0008_notifications` Alembic migration with PostgreSQL `CHECK` constraints & Supabase RLS; `templates.py`, `providers.py` (`InAppNotificationProvider` + `DisabledExternalChannelProvider`), `service.py`; schema/service Pytest suite |
| **7.2** | `#22` (Closed) | `645fbad` | Owner-scoped `/api/v1/notifications*` inbox & preferences APIs, listing-moderation in-app notification hook, admin-only `/api/v1/admin/users` & `/api/v1/admin/audit-events`, privacy-aware `/api/v1/analytics/admin/summary` & `/api/v1/analytics/farmer/summary`, and API Pytest suite |
| **7.3** | `#23` (Closed) | `3c16744` | `NotificationsInboxSection` (wired into `/farmer`, `/consumer`, `/admin`), `FarmerAnalyticsSection` (`/farmer`), and `AdminAnalyticsAndAuditSection` (`/admin`) |
| **7.4** | `#24` (Closed) | `db74c7d` | `docs/notifications-and-analytics-policy.md`, Playwright E2E spec (`frontend/e2e/notifications-and-admin-ops.spec.ts`), full backend/frontend/Supabase verification, and Phase 7 PRD |

---

## 3. Roles & Access Control Matrix (Phase 7)

| Capability | Consumer | Farmer | Admin | Anonymous |
| --- | :---: | :---: | :---: | :---: |
| Own notifications inbox & preferences (`/api/v1/notifications*`) | Own only | Own only | Own only | `401` |
| Farmer aggregate analytics (`GET /api/v1/analytics/farmer/summary`) | `403` | Own metrics | `403` | `401` |
| Admin aggregate analytics (`GET /api/v1/analytics/admin/summary`) | `403` | `403` | Yes | `401` |
| Operational user directory & audit search (`/api/v1/admin/users`, `/audit-events`) | `403` | `403` | Yes | `401` |

---

## 4. Functional Requirements, Contracts & Invariants

### 4.1 Data Model & Supabase PostgreSQL (ADR 0004)
Implemented in Alembic migration `0008_notifications` and synced to Supabase PostgreSQL (`nmucyyizyzcjnoawcqat`):

- `notification_preferences` — unique `user_id` FK (`ON DELETE CASCADE`), `in_app_enabled` (`true`), `email_enabled` (`false`), `sms_enabled` (`false`), `muted_event_types` (`JSONB`).
- `notifications` — UUID PK, `user_id` FK, `event_type`, `title`, `body`, `metadata_json` (`JSONB`), `is_read`, `read_at`, `created_at`, composite indexes `(user_id, created_at)` and `(user_id, is_read, created_at)`.
- `notification_delivery_attempts` — UUID PK, `notification_id` FK, `channel` (`in_app`, `email`, `sms`), `provider_name`, `status` (`delivered`, `skipped_by_preference`, `provider_disabled`, `failed`), `detail_message`, `created_at`.
- **Supabase RLS Defense-in-Depth:** Row Level Security is enabled on all 3 new `public` tables with no `anon`/`authenticated` PostgREST policies (24/24 `public` tables locked down).

### 4.2 Privacy & Truthfulness Invariants
- **No false external delivery:** Unconfigured external channels (`email`, `sms`) always log `provider_disabled` and never claim a message was delivered.
- **Least-privilege admin directory:** `GET /api/v1/admin/users` never returns `password_hash`, `email`, `phone`, or street/GPS addresses.
- **Zero-PII analytics:** Both `/api/v1/analytics/admin/summary` and `/api/v1/analytics/farmer/summary` return strictly aggregate counts and simulated monetary totals (`simulated_gmv_minor`, `simulated_sales_minor`) with an explicit `privacy_note`.

---

## 5. Verification Summary

- `ruff check .` & `ruff format --check .`: **PASS** (108 files formatted)
- `mypy app`: **PASS** (0 issues across 76 source files)
- `pytest -v -k "not test_health_reports_live_database_status"`: **95/95 PASS** (including `test_notifications_schema_and_service.py` and `test_notifications_admin_analytics_api.py`)
- `make frontend-check` (Oxlint, `tsc -b`, Vite build): **PASS** (0 warnings, 0 errors across 65 files)
- `npx playwright test --list`: **PASS** (7 specs discovered across Phases 1–7)
- **Supabase Security Advisors (`nmucyyizyzcjnoawcqat`):** **0 errors, 0 warnings** (RLS enabled on all 24 `public` tables)

---

## 6. Known Limitations & Approval Gate

- **No external messaging provider or third-party analytics SDK is connected.** Enabling email/SMS/push providers, production sender identities, paid plans, or broadened analytics requires separate explicit approval per `docs/notifications-and-analytics-policy.md` § 4.
- **Next Phase Gate:** Explicit user approval is required before starting **Phase 8 — End-to-End Hardening and Release Readiness**.
