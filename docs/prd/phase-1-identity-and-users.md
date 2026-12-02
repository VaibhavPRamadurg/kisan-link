# Kisan Link — Phase 1 PRD: Identity, Roles, and User Foundations

**Status:** Implemented & Verified (Phase 1.1 – 1.5)  
**Repository:** `VaibhavPRamadurg/kisan-link`  
**Stack:** React + Vite + TypeScript + Tailwind CSS | FastAPI + SQLAlchemy 2.x + Alembic | PostgreSQL (Supabase `ap-south-1` + optional Docker Compose)

---

## 1. Objective

Deliver the foundational identity, role-based access control (RBAC), user profile, geo-ready address book, and audit-logging vertical slice for **Kisan Link** across all three Release 1 roles (`farmer`, `consumer`, `admin`).

This phase establishes server-enforced security boundaries and truthful UI states so every subsequent vertical slice (catalog, pricing, crop ID, orders, logistics, notifications) inherits verified authentication, authorization, and auditability without workarounds.

---

## 2. Roles & Access Control Matrix

Each account holds one primary role in Release 1. Administrator accounts cannot self-register.

| Capability | Farmer | Consumer | Admin | Anonymous |
| --- | :---: | :---: | :---: | :---: |
| Read service health (`GET /api/v1/health`) | Yes | Yes | Yes | Yes |
| Self-register (`POST /api/v1/auth/register`) | Yes | Yes | Rejected (`422`) | No |
| Sign in / Refresh / Logout | Yes | Yes | Yes (seeded in non-prod) | No |
| Inspect own identity & capabilities (`/me`, `/permissions`) | Yes | Yes | Yes | `401` |
| Read & update own profile (`/users/me/profile`) | Yes | Yes | Yes | `401` |
| CRUD own geo-ready addresses (`/users/me/addresses`) | Yes | Yes | Yes | `401` |
| Access another user's address | `404` | `404` | `404` (own endpoint) | `401` |
| Override another user's profile (`/users/{id}/profile`) | `403` | `403` | Yes (audited) | `401` |

---

## 3. Functional Requirements & Implemented Contracts

### 3.1 Authentication & Session Lifecycle
- **Password Security:** Argon2id hashing (`argon2-cffi`). Passwords are never logged, returned in responses, or echoed in `422` validation error payloads.
- **Session Architecture:**
  - Short-lived signed JWT access token (`HS256`, 15 min default) kept strictly **in memory** on the frontend (never `localStorage`).
  - Opaque high-entropy refresh token stored in an **HttpOnly, `SameSite=Lax` cookie** (`kisan_refresh_token`, path `/api/v1/auth`) and persisted as a SHA-256 digest in `refresh_sessions`.
  - **Rotation & Replay Detection:** `POST /api/v1/auth/refresh` rotates the refresh cookie on every call; reusing an already-revoked token automatically revokes all active sessions for that user and returns `401 unauthenticated`.
- **Safe Failure Messages:** Login failures for unknown emails and wrong passwords return the identical generic `401` message (`"Invalid email or password."`).
- **Production Guardrails:** `Settings` refuses to boot with `APP_ENV=production` if `JWT_SECRET_KEY` is the dev placeholder or shorter than 32 characters, or if `COOKIE_SECURE` is `false`.

### 3.2 API Endpoints (Phase 1)
| Method | Path | Auth | Behavior |
| --- | --- | --- | --- |
| `POST` | `/api/v1/auth/register` | Public | Registers `farmer` or `consumer`, creates initial `Profile`, sets refresh cookie (`201`). Duplicate email returns `409`. |
| `POST` | `/api/v1/auth/login` | Public | Verifies Argon2 hash, sets refresh cookie, returns access token + user summary (`200`). |
| `POST` | `/api/v1/auth/refresh` | Cookie | Rotates refresh session, issues fresh access token (`200`). |
| `POST` | `/api/v1/auth/logout` | Cookie | Idempotently revokes active refresh session and clears cookie (`204`). |
| `GET` | `/api/v1/auth/me` | Bearer | Returns authenticated `UserSummary`. |
| `GET` | `/api/v1/auth/permissions` | Bearer | Returns server-enforced role + capability list per `docs/role-matrix.md`. |
| `GET` | `/api/v1/users/me/profile` | Bearer | Returns the caller's `Profile`. |
| `PATCH` | `/api/v1/users/me/profile` | Bearer | Updates `full_name`, `phone`, `farm_name`, `bio`. |
| `GET` | `/api/v1/users/me/addresses` | Bearer | Lists caller's addresses (`is_default DESC, created_at DESC`). |
| `POST` | `/api/v1/users/me/addresses` | Bearer | Creates address (optional paired WGS84 `latitude`/`longitude`); atomically swaps `is_default` (`201`). |
| `PATCH` | `/api/v1/users/me/addresses/{id}` | Bearer | Updates owned address (`404` for unowned/unknown IDs). |
| `DELETE` | `/api/v1/users/me/addresses/{id}` | Bearer | Deletes owned address (`204`; `404` for unowned/unknown IDs). |
| `PATCH` | `/api/v1/users/{user_id}/profile` | Admin | Audited profile override requiring `reason`; writes `AuditEvent` (`user.profile.admin_override`) in the same transaction. |

### 3.3 Data Model & Supabase PostgreSQL (ADR 0004)
Implemented in Alembic migration `0002_identity_and_audit` and synced to Supabase PostgreSQL (`kisan-link`, `ap-south-1`):
- `users` — UUID PK, unique normalized `email`, `password_hash`, `role` check constraint, `is_active`, UTC timestamps.
- `refresh_sessions` — UUID PK, `user_id` FK, unique `token_hash`, `expires_at`, `revoked_at`.
- `profiles` — UUID PK, unique `user_id` FK, `full_name`, `phone`, `farm_name`, `bio`.
- `addresses` — UUID PK, `user_id` FK, India address fields (`label`, `line1`, `line2`, `city`, `district`, `state`, `postal_code`), optional `latitude`/`longitude` (`Numeric(9, 6)` with WGS84 bounds check), `is_default`.
- `audit_events` — UUID PK, nullable `actor_id` FK, `action`, `target_type`, `target_id`, `payload_json` (`JSONB`), UTC `created_at`.
- **RLS Defense-in-Depth:** Row Level Security is enabled on all 6 `public` tables (`alembic_version` + 5 domain tables) with no `anon`/`authenticated` PostgREST policies, verified via Supabase `get_advisors` (0 errors, 0 warnings).

### 3.4 Frontend Experience
- **Typed API Client (`src/api/client.ts`):** `requestJson<T>` with `credentials: 'include'`, automatic Bearer token injection, single-flight `401` refresh retry, and structured `AppError` envelope parsing.
- **Auth & RBAC UX:** `AuthProvider`, `LoginPage`, `RegisterPage` (farmer/consumer only), `ProtectedRoute` (loading state, `/login` redirect preserving intended destination, `UnauthorizedPage` refusal screen), `AppShell` role-aware navigation, and truthful protected workspaces (`/farmer`, `/consumer`, `/admin`).
- **Profile & Geo-Ready Address Book (`/profile`):** Accessible forms with semantic labels, `role="alert"` / `role="status"` announcements, farmer-only `farm_name` field, default-address toggle, and explicit privacy notice that exact farm coordinates are never exposed publicly to consumers.

### 3.5 Non-Production Dev Seeding & E2E Tooling
- `backend/app/scripts/seed_dev.py` (`make seed-dev`): Idempotently seeds local demo `farmer`, `consumer`, and `admin` accounts and hard-aborts if `APP_ENV=production`.
- Playwright test framework configured in `frontend/playwright.config.ts` with `frontend/e2e/auth-and-profile.spec.ts` covering registration, role-blocking (`/admin`), profile/address persistence across reload, and cross-role address isolation.

---

## 4. Verification Summary

| Check | Result |
| --- | --- |
| Backend Ruff lint & format | **PASS** (35 files clean) |
| Backend strict `mypy app` | **PASS** (0 issues across 24 source files) |
| Backend Pytest suite | **43/44 PASS** (all security, audit, auth, RBAC, users, and dev-seeder tests pass; live DB health test runs once `.env` has `DATABASE_URL`) |
| Frontend `make frontend-check` (Oxlint, `tsc -b`, Vite build) | **PASS** (0 warnings, 0 errors) |
| Playwright E2E discovery (`npx playwright test --list`) | **PASS** (Phase 1 spec discovered) |
| Supabase `get_advisors(security)` | **PASS** (0 errors, 0 warnings) |

---

## 5. Out of Scope (Deferred to Later Phases)
- Produce catalog, farmer listings, inventory, and moderation (**Phase 2**).
- Market price observations and provenance (**Phase 3**).
- Crop identification upload and demo fallback (**Phase 4**).
- Cart, orders, and simulated payments (**Phase 5**).
- Shared-delivery eligibility engine and OpenStreetMap/Leaflet map UI (**Phase 6**).
- Notifications, admin console, and aggregate analytics (**Phase 7**).
