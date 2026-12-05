# Kisan Link — Operator Runbook (Release 1)

This runbook covers environment configuration, startup/health checks, observability, routine administrator operations, and incident response / rollback procedures for Kisan Link Release 1.

## 1. Environment Configuration

Copy `.env.example` to `.env` for local development or inject variables via your secret manager in staging/production. Never commit `.env` or production credentials to git.

| Variable | Required | Default (local) | Production requirement |
| --- | --- | --- | --- |
| `APP_ENV` | Yes | `local` | Must be `production` |
| `DATABASE_URL` | Yes | `postgresql+psycopg://kisan:kisan@localhost:5432/kisan_link` | Supabase PostgreSQL URI with `?sslmode=require` (pooler or direct) |
| `CORS_ORIGINS` | Yes | `http://localhost:5173,http://127.0.0.1:5173` | Exact HTTPS frontend origin(s), no wildcards |
| `JWT_SECRET_KEY` | Yes | Dev placeholder | Cryptographically random secret, `>= 32` chars; `Settings.validate_production_security()` refuses startup if default or `< 32` chars |
| `ACCESS_TOKEN_TTL_MINUTES` | No | `15` | Keep short (`<= 15` minutes) |
| `REFRESH_TOKEN_TTL_DAYS` | No | `7` | `7` days recommended; refresh tokens are rotated on use and stored hashed |
| `COOKIE_SECURE` | Yes | `false` | Must be `true` in production (enforced by `Settings.validate_production_security()`) |
| `UPLOAD_STORAGE_DIR` | No | `.local_uploads` | Persistent writable volume outside the web root (or approved object storage backend in a future phase) |
| `CROP_ID_MAX_BYTES` | No | `5242880` (5 MiB) | Keep bounded (`<= 5 MiB`) to prevent memory exhaustion |
| `CROP_ID_PROVIDER_MODE` | No | `demo_fallback` | `demo_fallback`, `unavailable`, or `gemini_vision` (opt-in with `GEMINI_API_KEY`) |
| `GEMINI_API_KEY` | Conditional | unset | Required only when `CROP_ID_PROVIDER_MODE=gemini_vision`; inject via secret manager, never log or commit |
| `GEMINI_CROP_ID_MODEL` | No | `gemini-4-hydrogen` | Current Gemini multimodal model used by `GeminiVisionCropProvider` (`store=False`) |
| `DATA_GOV_IN_API_KEY` | Conditional | unset | Free API key from `https://data.gov.in` required for live daily Agmarknet mandi price sync (`POST /api/v1/admin/pricing/sync-agmarknet` or `make sync-mandi`); never log or commit |
| `AGMARKNET_RESOURCE_ID` | No | `9ef84268-d588-465a-a308-a864a43d0070` | Official Government of India Agmarknet Daily Mandi Prices resource ID on `data.gov.in` |
| `VITE_API_BASE_URL` | Frontend | empty (uses Vite proxy) | Exact HTTPS API origin when frontend and backend are hosted on separate origins |

## 2. Startup & Health Verification

### Local Development
```bash
# Apply database migrations
make migrate

# (Optional, dev/staging only) Seed demo catalog, price observations, and dev accounts
make seed-dev

# Start FastAPI backend (http://127.0.0.1:8000)
make api

# Start React/Vite frontend (http://127.0.0.1:5173)
make web
```

### Health & Readiness Checks
- **Health endpoint:** `GET /api/v1/health`
  - Returns `200 OK` with `{"status": "ok", "database": "ok", ...}` when the API and PostgreSQL connection are healthy.
  - Returns `503 Service Unavailable` when the database cannot be reached.
- **OpenAPI schema:** `GET /openapi.json` (verifies FastAPI startup and route registration).
- **Security headers check:** Every response includes `X-Request-ID`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, and `Permissions-Policy`.

## 3. Observability & Privacy-Safe Logging

- **Request correlation (`X-Request-ID`):** `SecurityAndRequestIdMiddleware` (`backend/app/core/observability.py`) echoes a sanitized caller-supplied `X-Request-ID` (max 128 chars, `[A-Za-z0-9._-]`) or generates a UUID4 per request.
- **Structured access logs:** Logger `kisan_link.access` logs `request_id`, HTTP `method`, `path` (no query string), `status_code`, and `duration_ms`.
- **Privacy invariant:** Authorization headers, cookies, passwords, email addresses, phone numbers, and request bodies are **never** logged.
- **Audit trail:** All sensitive mutations (admin profile overrides, listing moderation, price source/observation creation, delivery batch assignment/dispatch, payment state changes) write immutable records to `audit_events` and are searchable by admins at `GET /api/v1/admin/audit-events`.

## 4. Routine Administrator Workflows

1. **Listing Moderation:** Review pending farmer listings in the Admin workspace (`/admin`), approve or reject with a reason. Moderation automatically emits an in-app notification to the farmer and an `audit_events` record.
2. **Market Price Governance:** Register verified sources and append observations with explicit provenance (`verified`, `estimated`, `manual`, `demo`). Demo sources cannot record verified prices, and estimates require method, version, and confidence metadata.
3. **Shared-Delivery Dispatch:** Define service areas and delivery batches; assign only orders passing all 6 feasibility checks (service area, status, window overlap, capacity/weight, handling compatibility, no active assignment).
4. **User & Audit Oversight:** Inspect user directory (`GET /api/v1/admin/users`), review immutable audit events (`GET /api/v1/admin/audit-events`), and monitor privacy-safe aggregate metrics (`GET /api/v1/analytics/admin/summary`).

## 5. Incident Response & Rollback Outline

### Triage Steps
1. Check `GET /api/v1/health` and correlate failing requests via `X-Request-ID` in backend logs.
2. Check Supabase PostgreSQL health, connection pooler saturation, and security/performance advisors.
3. Review recent `audit_events` for unexpected operational changes.

### Application Rollback
1. Re-deploy the previous known-good container/build artifact for the backend and frontend.
2. **Do not** run destructive Alembic downgrades against production data without an explicit backup and review (see [migration-and-backup-restore.md](migration-and-backup-restore.md)).
3. If `JWT_SECRET_KEY` is suspected compromised:
   - Rotate `JWT_SECRET_KEY` immediately in the secret manager and restart API workers.
   - All active access tokens invalidate immediately; revoke refresh tokens in `refresh_tokens` if needed so users re-authenticate cleanly.
4. If an uploaded crop-ID storage issue occurs, switch `CROP_ID_PROVIDER_MODE=unavailable` and restart the API so users receive an honest unavailable state without taking down the marketplace.
