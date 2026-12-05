# Deployment Plan & Known Limitations (Release 1)

> **Important:** This document is a **deployment plan only**. No production deployment, release tag, or public publishing has been executed. Deploying to any live environment requires explicit user approval.

## 1. Proposed Production Deployment Architecture

| Component | Recommended Hosting | Notes |
| --- | --- | --- |
| **Frontend** (`frontend/dist`) | Static CDN / Cloud Run / Vercel / Cloudflare Pages | Built via `cd frontend && npm run build`; set `VITE_API_BASE_URL` to the production HTTPS API origin |
| **Backend API** (`backend/app/main.py`) | Containerized FastAPI on Google Cloud Run (or equivalent HTTPS PaaS) | Run with `uvicorn app.main:app --host 0.0.0.0 --port $PORT --proxy-headers`; set `APP_ENV=production`, `COOKIE_SECURE=true`, strong `JWT_SECRET_KEY` (`>= 32` chars) |
| **Database** | Supabase managed PostgreSQL (`ap-south-1` / Mumbai) | Connection pooling enabled, SSL required (`sslmode=require`), RLS enabled on all 24 `public` tables (ADR 0004) |
| **Uploaded Media** (`UPLOAD_STORAGE_DIR`) | Persistent volume or approved object storage (e.g., GCS / Supabase Storage) | Local disk is ephemeral on serverless platforms; configure persistent storage before enabling crop-ID uploads in production |

## 2. Pre-Deployment Release Checklist

Before approving a production deployment, confirm every item:

- [ ] Production secrets provisioned in secret manager (`DATABASE_URL`, `JWT_SECRET_KEY >= 32 chars`, `CORS_ORIGINS`, `APP_ENV=production`, `COOKIE_SECURE=true`).
- [ ] Supabase automated backups (and PITR for production) verified and restore drill completed.
- [ ] `alembic upgrade head` executed against target database and verified at `0008_notifications (head)`.
- [ ] Supabase security advisor confirms `0` errors and `0` warnings (all 24 `public` tables have RLS enabled).
- [ ] All backend checks pass (`ruff`, `mypy`, `pytest` including live-DB health test).
- [ ] All frontend checks pass (`oxlint`, `tsc -b`, `vite build`) and all 7 Playwright E2E specs pass against the running staging stack.
- [ ] First administrator account provisioned securely (admin self-registration is blocked by design).

## 3. Known Limitations & Gated Integrations (Release 1)

Release 1 intentionally enforces strict truthfulness boundaries. None of the following are active until explicitly approved, engineered, and verified in a subsequent phase:

| Capability | Current Release 1 Behavior | Approval / Prerequisites Required to Upgrade |
| --- | --- | --- |
| **Payments** | **Simulated only** (`is_simulated = true`, no card/UPI/bank data accepted or stored) | Explicit approval, gateway selection (e.g., Razorpay/Stripe), PCI/security review, webhook reconciliation, refund policy |
| **Crop Identification** | **Pluggable provider (Phase 9B):** defaults to `demo_fallback` / `unavailable`; opt-in `gemini_vision` (`gemini-4-hydrogen` via `google-genai` Interactions API, `store=False`) returns clearly labelled **unverified AI visual suggestions** (`completed_ai`) | Configure `CROP_ID_PROVIDER_MODE=gemini_vision` + `GEMINI_API_KEY` in secret manager; never claim certified agronomic or pest/disease diagnosis without formal evaluation |
| **Market Price Feeds** | **Official Govt. of India Agmarknet (`data.gov.in`) live sync supported (Phase 10A)** via `DATA_GOV_IN_API_KEY` (`POST /api/v1/admin/pricing/sync-agmarknet` & `make sync-mandi`), alongside admin-curated observations with explicit provenance and freshness tracking | Configure free `DATA_GOV_IN_API_KEY` from `data.gov.in` in `.env` / secret manager; demo seed observations remain clearly labelled `demo` until replaced by verified syncs |
| **Maps & Geolocation UI** | **Leaflet + OpenStreetMap active (Phase 9A)** for farmer/consumer pin-drop address entry and Admin Shared-Delivery Dispatch Map; **not** live vehicle GPS tracking | Explicit approval required for any paid routing/directions API or real-time GPS vehicle telemetry |
| **Email & SMS Notifications** | **In-app notifications active**; email and SMS providers are disabled (`disabled` delivery attempts) | Explicit approval and credentials for an email/SMS provider (e.g., Resend, SendGrid, Twilio), sender domain verification, and opt-out controls |
| **File Storage** | **Local filesystem storage** (`LocalFileStorage`) behind `FileStorageBackend` abstraction | Approval and configuration of managed object storage (e.g., GCS or Supabase Storage) for multi-instance production deployments |
| **Live Browser E2E Verification** | All 7 Playwright E2E specs are authored and discovered via `npx playwright test --list`; live browser execution requires local `.env` + running backend/frontend | Run `npx playwright test` in a configured staging/local environment with live DB |
