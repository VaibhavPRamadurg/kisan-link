# Phase 9B PRD — Gemini Vision Crop Identification Integration

**Status:** Complete (Ready for Commit/Push Approval)  
**GitHub Issues:** `#33` (9B.1), `#34` (9B.2), `#35` (9B.3)  
**Alembic Head:** `0009_crop_id_completed_ai (head)`

---

## 1. Objective & Scope

Integrate the official **`google-genai` Python SDK** (`Interactions API`, `gemini-4-hydrogen`) behind Kisan Link's existing `CropInferenceProvider` protocol so farmers can optionally receive real multimodal visual crop suggestions while upholding every privacy, safety, and truthfulness rule in `AGENTS.md`:

- **Opt-in & safe fallback:** Defaults to `demo_fallback`; setting `CROP_ID_PROVIDER_MODE=gemini_vision` + `GEMINI_API_KEY` enables `GeminiVisionCropProvider`. If `GEMINI_API_KEY` is missing, the backend safely falls back to `UnavailableCropProvider`.
- **Privacy-first (`store=False`):** Every Gemini Interactions API request sets `store=False` so farmer crop photos are not retained on Gemini servers.
- **Strict non-diagnostic boundary:** System instructions, JSON Schema structured output, API responses (`completed_ai`), and UI badges clearly frame results as **unverified AI visual suggestions** and forbid pest/disease diagnosis or chemical treatment recommendations.

---

## 2. Deliverables Completed

| Sub-Phase | Issue | Summary | Key Files |
| --- | --- | --- | --- |
| **9B.1** | `#33` | Added `google-genai>=3.5.0` (`3.7.0` installed in `.venv`), `CropIdentificationStatus.COMPLETED_AI`, Alembic migration `0009_crop_id_completed_ai.py`, `GeminiVisionCropProvider` (`client.interactions.create`, `gemini-4-hydrogen`, `store=False`, JSON Schema `response_format`), and 4 mocked unit/API tests | `backend/pyproject.toml`, `backend/app/core/config.py`, `backend/app/domains/crop_id/{models,providers}.py`, `backend/alembic/versions/0009_crop_id_completed_ai.py`, `backend/tests/test_crop_id_gemini_provider.py` |
| **9B.2** | `#34` | Exposed `visual_observations` on `CropIdentificationResponse`, added authenticated `GET /api/v1/crop-identifications/provider-status` (no secrets), and upgraded `CropIdentificationSection.tsx` with `completed_ai` badge, percentage confidence, visual observations list, and active-provider banner | `backend/app/domains/crop_id/{schemas,router}.py`, `frontend/src/features/cropId/{types,api,CropIdentificationSection}.tsx` |
| **9B.3** | `#35` | Updated `.env.example`, crop-ID policy doc, operator runbook, deployment/limitations register, and published Phase 9B PRD | `.env.example`, `docs/crop-identification-policy-and-eval-plan.md`, `docs/release/{operator-runbook,deployment-plan-and-known-limitations}.md`, `docs/prd/phase-9b-gemini-crop-id.md` |

---

## 3. Enabling Gemini Vision Locally

1. Apply migration `0009_crop_id_completed_ai` to your PostgreSQL / Supabase database:
   ```bash
   make migrate
   ```
2. Add to your local `.env` (never commit `.env`):
   ```bash
   CROP_ID_PROVIDER_MODE=gemini_vision
   GEMINI_API_KEY=<your-gemini-api-key>
   GEMINI_CROP_ID_MODEL=gemini-4-hydrogen
   ```
3. Restart `make api` and upload a crop photo from the Farmer workspace (`/farmer`).

---

## 4. Verification Results

- **Backend:** `ruff check .` (0 errors), `ruff format --check .` (113 files), `mypy app` (0 issues across 77 source files), `pytest -q -k "not test_health_reports_live_database_status"` (**103/103** passed, 0 warnings), `alembic heads` (`0009_crop_id_completed_ai (head)`).
- **Frontend:** `make frontend-check` (`oxlint` **0 warnings, 0 errors** across 69 files, `tsc -b` 0 errors, `vite build` clean), `npm audit --omit=dev` (**0 vulnerabilities**).
- **Playwright:** `npx playwright test --list` — **9 tests in 8 files** discovered cleanly.
- **Not run locally (environment-gated):** Live Gemini API call (requires user-supplied `GEMINI_API_KEY`), live Supabase `make migrate` for `0009_crop_id_completed_ai` (Supabase MCP `apply_migration` was auto-cancelled by client confirmation policy), and live browser Playwright suite.
