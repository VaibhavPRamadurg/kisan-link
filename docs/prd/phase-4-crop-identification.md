# Kisan Link — Phase 4 PRD: Crop Identification Foundation

**Status:** Implemented & Verified (Phase 4.1 – 4.4)  
**Repository:** `VaibhavPRamadurg/kisan-link`  
**Stack:** React + Vite + TypeScript + Tailwind CSS | FastAPI + SQLAlchemy 2.x + Alembic | PostgreSQL (Supabase `nmucyyizyzcjnoawcqat`, `ap-south-1`, ADR 0004)

---

## 1. Objective

Deliver a truthful, access-controlled **Crop Identification Foundation** with safe image intake, a provider-agnostic storage layer, a pluggable `CropInferenceProvider` contract, and unmistakable demo/unavailable UI states:

- **Farmers** upload crop photos (`JPEG`, `PNG`, `WebP`, max `5 MiB`) after reviewing a plain-language privacy/consent notice and a prominent non-diagnostic demo banner, and review their own submission history.
- **Administrators** can inspect submissions and downloaded images for operational oversight with full `AuditEvent` trails.
- **Truthfulness & Extensibility Guarantee:** No trained model or external AI API is active yet. Every output is unmistakably labelled as a demo placeholder or unavailable state, no pest/disease or treatment claims are made, and a future model (e.g. Gemini Vision API or a fine-tuned vision classifier) can be added by implementing `CropInferenceProvider` without rewriting upload, storage, auth, product, or order code.

---

## 2. Delivered Vertical Slices & GitHub Traceability

| Slice | GitHub Issue | Commit | Scope Delivered |
| --- | :---: | :---: | --- |
| **4.1** | `#9` (Closed) | `27b59bf` | `crop_identification_requests` SQLAlchemy 2.x model, `0005_crop_identification` Alembic migration with PostgreSQL `CHECK` constraints + Supabase RLS, magic-byte & 5 MiB image validation (`validation.py`), path-safe `FileStorageBackend` / `LocalFileStorage` (`storage.py`), and schema/storage Pytest suite |
| **4.2** | `#10` (Closed) | `0879216` | Pluggable `CropInferenceProvider` protocol + `DemoFallbackCropProvider`, `UnavailableCropProvider`, and test-only `DeterministicFixtureCropProvider`; authenticated `/api/v1/crop-identifications` upload/list/detail/image endpoints with consent, ownership isolation & `AuditEvent` logging; RBAC/provider Pytest suite |
| **4.3** | `#11` (Closed) | `0b2d8a6` | Multipart `FormData` support in `frontend/src/api/client.ts` (plus admin pricing auth/body fix), Farmer Crop Identification UI (`frontend/src/features/cropId/CropIdentificationSection.tsx`) wired into `/farmer` with consent checkbox, demo banner, provenance cards, and cursor history |
| **4.4** | `#12` (Closed) | `7e165d7` | `docs/crop-identification-policy-and-eval-plan.md`, Playwright E2E spec (`frontend/e2e/crop-identification.spec.ts`), full backend/frontend/Supabase verification, and Phase 4 PRD |

---

## 3. Roles & Access Control Matrix (Phase 4)

| Capability | Farmer | Consumer | Admin | Anonymous |
| --- | :---: | :---: | :---: | :---: |
| Upload crop photo (`POST /api/v1/crop-identifications`) | Yes (audited) | `403` | Yes (audited) | `401` |
| List own submissions (`GET /api/v1/crop-identifications`) | Own only | `403` | All | `401` |
| View single submission (`GET /api/v1/crop-identifications/{id}`) | Own only (`404` other) | `403` | All | `401` |
| Download uploaded image (`GET /api/v1/crop-identifications/{id}/image`) | Own only (`404` other) | `403` | All | `401` |

---

## 4. Functional Requirements, Contracts & Invariants

### 4.1 Data Model & Supabase PostgreSQL (ADR 0004)
Implemented in Alembic migration `0005_crop_identification` and synced to Supabase PostgreSQL (`nmucyyizyzcjnoawcqat`):

- `crop_identification_requests` — UUID PK, `user_id` FK (`users.id`, `ON DELETE RESTRICT`), unique `storage_key`, sanitized `original_filename`, `content_type` (`image/jpeg`, `image/png`, `image/webp`), `file_size_bytes` (`CHECK > 0`), `sha256_hex` (`CHECK length = 64`), `consent_accepted` (`CHECK = true`), `processing_status` (`pending`, `completed_demo`, `unavailable`, `failed`), `is_fallback`, `provider_name`, `model_version`, `predicted_crop_label`, `confidence_score` (`Numeric(4,3)` in `[0, 1]`), `disclaimer_text`, `error_code`, `error_message`, `raw_metadata` (`JSONB`), UTC timestamps, plus composite indexes on `(user_id, created_at)` and `(processing_status, created_at)`.
- **Supabase RLS Defense-in-Depth:** Row Level Security is enabled on `public.crop_identification_requests` with no `anon`/`authenticated` PostgREST policies (12/12 `public` tables locked down).

### 4.2 Security, Privacy & Truthfulness Invariants
- **Magic-byte validation:** Rejects empty files (`422`), files `> 5 MiB` (`413`, bounded read without unbounded memory buffering), unsupported MIME types (`422`), and spoofed MIME/extension headers that do not match JPEG/PNG/WebP magic bytes (`422`).
- **Path-safe storage:** Server-generated UUID storage keys (`crop-id/<user_id>/<uuid><ext>`) confine writes inside the configured storage root and reject traversal patterns (`..`, leading `/`, `\`). `storage_key` is never returned in API JSON.
- **Explicit consent & audit trail:** Rejects uploads when `consent_accepted` is false (`422`), records `crop_identification.created` in `audit_events`, and serves images with `X-Content-Type-Options: nosniff` and `Cache-Control: private, no-store`.
- **Graceful failure degradation:** Unexpected provider exceptions are caught and persisted as honest `failed` records (`error_code = "PROVIDER_ERROR"`) without leaking internal tracebacks or inventing a crop label.
- **No pest/disease/treatment claims:** Strictly excluded from both API and UI copy.

### 4.3 API Contract Summary

| Method | Path | Auth | Behavior |
| --- | --- | --- | --- |
| `POST` | `/api/v1/crop-identifications` | Farmer / Admin | Multipart upload (`file` + `consent_accepted=true`), validates & stores image, invokes `CropInferenceProvider`, audits (`201`) |
| `GET` | `/api/v1/crop-identifications` | Farmer / Admin | Cursor-paginated history (`limit`, `cursor`; owner-scoped for farmers, all for admins) |
| `GET` | `/api/v1/crop-identifications/{id}` | Farmer / Admin | Provenance-complete detail (`404` for other users) |
| `GET` | `/api/v1/crop-identifications/{id}/image` | Farmer / Admin | Access-controlled binary image response (`404` for other users) |

### 4.4 Frontend Experience (`frontend/src/features/cropId/`)
- **Farmer Workspace (`/farmer` — `CropIdentificationSection.tsx`):** Prominent amber demo-placeholder banner, accessible upload form (`JPEG`/`PNG`/`WebP`, max 5 MiB) with required privacy/storage consent checkbox, client- and server-side error announcements, unmistakable status badges (`Demo placeholder — not a verified diagnosis`, `Unavailable`, `Failed`), provider/model version/disclaimer cards, and cursor-paginated history.

### 4.5 Governance Docs & E2E Tooling
- `docs/crop-identification-policy-and-eval-plan.md`: Intake validation, access control, 90-day target retention policy, pluggable provider contract, future model evaluation plan (target classes, data rights, held-out metrics, confidence thresholds, bias/coverage limits, human review path, `CROP_ID_PROVIDER_MODE=unavailable` rollback), and external model approval gate.
- `frontend/e2e/crop-identification.spec.ts`: Playwright E2E spec verifying demo disclosure, consent check, image upload, unmistakable demo placeholder output, and consumer isolation.

---

## 5. Verification Summary

- `ruff check .` & `ruff format --check .`: **PASS** (69 files formatted)
- `mypy app`: **PASS** (0 issues across 46 source files)
- `pytest -v -k "not test_health_reports_live_database_status"`: **77/77 PASS** (including `test_crop_id_schema_and_storage.py` and `test_crop_id_api.py`)
- `make frontend-check` (Oxlint, `tsc -b`, Vite build): **PASS** (0 warnings, 0 errors across 44 files)
- `npx playwright test --list`: **PASS** (4 specs discovered across Phases 1–4)
- **Supabase Security Advisors (`nmucyyizyzcjnoawcqat`):** **0 errors, 0 warnings** (RLS enabled on all 12 `public` tables)

---

## 6. Known Limitations & Approval Gate

- **No trained ML model or external Vision API is connected.** Enabling any real model (e.g. Gemini Vision API or a fine-tuned classifier) requires separate explicit approval per `docs/crop-identification-policy-and-eval-plan.md` § 5.
- Live browser execution of Playwright specs and `test_health_reports_live_database_status` await a local `.env` with `DATABASE_URL` and running local dev servers.
- **Next Phase Gate:** Explicit user approval is required before starting **Phase 5 — Cart, Orders, and Simulated Payments**.
