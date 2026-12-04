# Phase 9A PRD — Leaflet + OpenStreetMap Pin-Drop & Admin Dispatch Map

**Status:** Complete (Ready for Commit/Push Approval)  
**GitHub Issues:** `#29` (9A.1), `#30` (9A.2), `#31` (9A.3), `#32` (9A.4)  
**Database Migration Required:** None (reuses existing `addresses.latitude` / `addresses.longitude` WGS84 columns and `orders.delivery_address_snapshot` JSONB)

---

## 1. Objective & Scope

Provide free, API-key-free interactive OpenStreetMap maps powered by Leaflet so:
1. **Farmers and Consumers** can accurately pin their farm pickup or home delivery coordinates directly on a map in the Address Book (`/profile`), with bidirectional keyboard-accessible coordinate inputs and optional browser geolocation.
2. **Administrators** can open a **Shared-Delivery Dispatch Map** for any delivery batch in `/admin` to visually inspect deduplicated farmer pickup locations alongside consumer dropoff stops, while preserving strict privacy (exact farm coordinates never leak publicly) and truthfulness (stored coordinates only, never live vehicle GPS tracking).

---

## 2. Deliverables Completed

| Sub-Phase | Issue | Summary | Key Files |
| --- | --- | --- | --- |
| **9A.1** | `#29` | Checkout coordinate snapshots in `Order.delivery_address_snapshot`; admin-only `GET /api/v1/admin/logistics/batches/{batch_id}/map` with batched queries, deduplicated farmer pickups, consumer dropoffs, unmapped stop counts, and `403` RBAC enforcement | `backend/app/domains/orders/service.py`, `backend/app/domains/logistics/{schemas,service,router}.py`, `backend/tests/test_logistics_dispatch_map_api.py` |
| **9A.2** | `#30` | Installed `leaflet` + `@types/leaflet`; built self-contained SVG pin icons (`leafletSetup.ts`) and reusable `LocationPickerMap.tsx` (click/drag pin, browser geolocation, clear pin, OpenStreetMap attribution, privacy disclosure); integrated into `AddressBookSection.tsx` | `frontend/package.json`, `frontend/src/features/maps/{leafletSetup,LocationPickerMap}.tsx`, `frontend/src/features/users/AddressBookSection.tsx`, `frontend/src/index.css` |
| **9A.3** | `#31` | Built `DispatchBatchMap.tsx` with distinct `F` (green farmer pickup) & `D` (clay consumer dropoff) pins, auto-fit bounds, safe DOM popups, accessible stop list, missing-coordinate flags, and non-live-GPS disclosure; wired into every batch card in `AdminLogisticsSection.tsx` | `frontend/src/features/logistics/{types,api,DispatchBatchMap,AdminLogisticsSection}.tsx` |
| **9A.4** | `#32` | Added Playwright E2E spec for pin-drop & admin dispatch map, updated truthfulness docs & workspace copy, and published Phase 9A PRD | `frontend/e2e/maps-and-dispatch.spec.ts`, `frontend/src/features/workspaces/RoleWorkspacePage.tsx`, `docs/release/deployment-plan-and-known-limitations.md`, `docs/prd/phase-9a-leaflet-maps.md` |

---

## 3. Privacy & Truthfulness Guarantees

- **Zero public farm-coordinate leakage:** `GET /api/v1/admin/logistics/batches/{batch_id}/map` requires `UserRole.ADMIN` (`403` for farmers and consumers). Public listing endpoints continue to return only `location_label` (district/area text).
- **Honest tracking boundaries:** Every dispatch map response returns `is_live_tracking: false` and renders a prominent notice: *"Pins show saved farm pickup addresses and order delivery coordinates for admin coordination only. This is not live vehicle GPS tracking."*
- **OpenStreetMap compliance:** Standard OSM tile layer includes required `© OpenStreetMap contributors` attribution; no paid mapping/routing API keys are required.
- **Accessible fallback:** Every map view pairs the interactive canvas with keyboard-accessible numeric inputs (`AddressBookSection`) or structured text stop lists (`DispatchBatchMap`).

---

## 4. Verification Results

- **Backend:** `ruff check .` (0 errors), `ruff format --check .` (111 files formatted), `mypy app` (0 issues across 77 source files), `pytest` (**99/99** passed, excluding live-DB health check).
- **Frontend:** `make frontend-check` (`oxlint` 0 warnings / 0 errors across 68 files, `tsc -b` 0 errors, `vite build` clean), `npm audit --omit=dev` (0 vulnerabilities).
- **Playwright:** `cd frontend && npx playwright test --list` discovers **9 tests across 8 files** (including 2 new tests in `maps-and-dispatch.spec.ts`). Live browser execution remains environment-gated on a local `.env` + running `make api` / `make web`.

---

## 5. Next Approval Gate

- **Phase 9B (Optional):** **Gemini Vision Crop-ID Integration** — replace the demo crop-ID fallback behind `CropIdentificationProvider` with a real Gemini multimodal provider (`google-genai`), explicit model/confidence provenance, and graceful fallback when `GEMINI_API_KEY` is absent. Requires explicit user approval before introducing external Gemini API calls.
