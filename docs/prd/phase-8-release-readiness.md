# Phase 8 PRD — End-to-End Hardening & Release Readiness

**Status:** Complete (Release 1 Code & Documentation Complete — Not Deployed)  
**GitHub Issues:** `#25` (8.1), `#26` (8.2), `#27` (8.3), `#28` (8.4)  
**Database Head:** `0008_notifications (head)` on Supabase PostgreSQL (`nmucyyizyzcjnoawcqat`, `ap-south-1`, ADR 0004)

---

## 1. Objective & Scope

Phase 8 hardens Kisan Link across security, privacy, observability, accessibility, truthfulness disclosures, and operational readiness so Release 1 is verifiable, auditable, and ready for an explicit user decision on deployment or post-Release-1 upgrades.

## 2. Deliverables Completed

| Sub-Phase | Issue | Summary | Key Files |
| --- | --- | --- | --- |
| **8.1** | `#25` | HTTP security headers (`nosniff`, `DENY`, `Referrer-Policy`, `Permissions-Policy`), `X-Request-ID` request correlation, privacy-safe structured access logging, and hardening tests | `backend/app/core/observability.py`, `backend/app/main.py`, `backend/tests/test_hardening_and_security_headers.py` |
| **8.2** | `#26` | Frontend accessibility audit (skip-to-main-content link, `<main id="main-content" tabIndex={-1}>`, `:focus-visible`, 0 unlabeled form controls, 0 non-interactive `onClick`), Release 1 truthfulness copy alignment, and audit documentation | `frontend/src/components/AppShell.tsx`, `frontend/index.html`, `frontend/src/App.tsx`, `frontend/src/features/workspaces/RoleWorkspacePage.tsx`, `docs/accessibility-and-truthfulness-review.md` |
| **8.3** | `#27` | Complete operator runbook, migration/backup/restore guide, and deployment plan with known-limitations register (plan only — no deployment) | `docs/release/operator-runbook.md`, `docs/release/migration-and-backup-restore.md`, `docs/release/deployment-plan-and-known-limitations.md` |
| **8.4** | `#28` | Final end-to-end verification evidence across backend, frontend, Playwright specs, dependencies, and Supabase advisors; Phase 8 Release Readiness PRD | `docs/prd/phase-8-release-readiness.md` |

---

## 3. Final Verification Evidence

### Backend Verification
| Check | Command | Result |
| --- | --- | --- |
| Linting | `cd backend && ../.venv/bin/ruff check .` | **PASS** — `All checks passed!` |
| Formatting | `cd backend && ../.venv/bin/ruff format --check .` | **PASS** — `110 files already formatted` |
| Static Typing | `cd backend && ../.venv/bin/mypy app` | **PASS** — `Success: no issues found in 77 source files` |
| Unit & API Tests | `cd backend && ../.venv/bin/pytest -q -k "not test_health_reports_live_database_status"` | **PASS** — `97 passed` |
| Migration Chain | `cd backend && ../.venv/bin/alembic heads && ../.venv/bin/alembic history` | **PASS** — Single head `0008_notifications (head)`, unbroken chain `0001` → `0008` |
| Secret Tracking | `git ls-files \| grep -E '(^\|/)\.env($\|\.)'` | **PASS** — Only `.env.example` tracked |

### Frontend & E2E Verification
| Check | Command | Result |
| --- | --- | --- |
| Linting | `cd frontend && npm run lint` (`oxlint`) | **PASS** — `0 warnings, 0 errors` across 65 files |
| Typecheck | `cd frontend && npm run typecheck` (`tsc -b`) | **PASS** — `0 errors` |
| Production Build | `cd frontend && npm run build` (`vite build`) | **PASS** — Built cleanly in 99ms (`dist/assets/index-*.js`) |
| Production Dependency Audit | `cd frontend && npm audit --omit=dev` | **PASS** — `found 0 vulnerabilities` |
| Playwright Spec Discovery | `cd frontend && npx playwright test --list` | **PASS** — `7 tests in 7 files` discovered cleanly |

### Supabase Database Advisors (`nmucyyizyzcjnoawcqat`)
| Advisor | Result | Notes |
| --- | --- | --- |
| `get_advisors(security)` | **0 errors, 0 warnings** | 24 `INFO` (`rls_enabled_no_policy`) — intentional per ADR 0004: all 24 `public` tables have RLS enabled with zero `anon`/`authenticated` PostgREST policies so access flows solely through FastAPI |
| `get_advisors(performance)` | **0 errors** | 12 `WARN` (`duplicate_index` where explicit indexes mirror unique constraints), 4 `INFO` (`unindexed_foreign_keys`), 54 `INFO` (`unused_index` on freshly seeded DB) — tracked as low-risk post-Release-1 schema hygiene |

---

## 4. Environment-Gated Checks Not Run Locally

The following checks require a configured local `.env` with a live `DATABASE_URL` and running dev servers, and were **not** executed in this offline workspace:

1. **Live-DB Health Test:**
   ```bash
   cd backend && ../.venv/bin/pytest tests/test_health.py
   ```
2. **Live Browser Playwright E2E Suite (7 specs):**
   ```bash
   # Terminal 1: make api
   # Terminal 2: make web
   # Terminal 3:
   cd frontend && npx playwright test
   ```
   *(All 7 specs — `auth-and-profile`, `listings-lifecycle`, `price-intelligence`, `crop-identification`, `orders-and-simulated-payments`, `shared-delivery-logistics`, `notifications-and-admin-ops` — are authored and verified by `npx playwright test --list`.)*

---

## 5. Known Limitations & Approval Gate

- **No deployment, release tag, or public publishing** has been performed.
- All Release 1 truthfulness boundaries remain intact:
  - Payments are **simulated only** (no real gateway, no stored card/UPI credentials).
  - Crop identification uses a **labelled demo/unavailable fallback** (no trained AI model active).
  - Market prices are **admin-curated / seeded with explicit provenance** (no unapproved live feed).
  - Shared delivery uses **structured coordinates and 6 transparent feasibility rules** (no live map tiles or carrier APIs).
  - Notifications are **in-app only** (email and SMS providers disabled).

### Next Decision Gate (Requires Explicit User Approval)
With **Phases 0–8 (Release 1)** complete, the next step is up to your explicit approval:
1. **Post-Release-1 Feature Upgrades (Phase 9+):**
   - **Gemini Vision Crop-ID Integration** (replacing the demo fallback behind the existing `CropIdentificationProvider` interface with explicit model provenance and disclosure).
   - **Leaflet + OpenStreetMap Integration** (interactive pin-drop address picker for farmers/consumers + Admin Shared-Delivery Dispatch Map using existing `latitude`/`longitude` columns).
2. **Staging / Production Deployment:** Executing the deployment plan in [deployment-plan-and-known-limitations.md](../release/deployment-plan-and-known-limitations.md) after live-DB & live-Playwright verification.
