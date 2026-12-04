# Crop Identification — Image Retention, Privacy & Future Model Evaluation Plan

This document governs Kisan Link's **Crop Identification** domain (Phase 4) and establishes the evaluation, safety, and approval requirements before any real ML model or external Vision API is enabled.

---

## 1. Current Product Truthfulness Boundary

- **Supported provider modes (`CROP_ID_PROVIDER_MODE`):**
  - `demo_fallback` (default): `DemoFallbackCropProvider` returns `is_fallback = true`, `processing_status = "completed_demo"`, and a demo placeholder disclaimer.
  - `unavailable`: `UnavailableCropProvider` returns `is_fallback = true`, `processing_status = "unavailable"`.
  - `gemini_vision` (Phase 9B, opt-in via `GEMINI_API_KEY`): `GeminiVisionCropProvider` invokes `gemini-4-hydrogen` via the official `google-genai` Interactions API with **`store=False`** (images are not retained server-side by Gemini) and returns `is_fallback = false`, `processing_status = "completed_ai"`, bounded `confidence_score`, `visual_observations`, and an explicit **unverified AI visual suggestion** disclaimer. If `GEMINI_API_KEY` is missing, the backend safely falls back to `UnavailableCropProvider`.
- **Strictly out of scope:** Pest diagnosis, plant disease diagnosis, soil/fertilizer prescriptions, and pesticide/chemical treatment recommendations are **not** provided (and are explicitly forbidden in the Gemini system instruction and disclaimers).

---

## 2. Image Intake, Access Control & Retention Policy

### 2.1 Intake Validation
- **Allowed formats:** `image/jpeg`, `image/png`, and `image/webp` only, verified by magic-byte file headers (`backend/app/domains/crop_id/validation.py`). Declared MIME types or extensions that do not match magic bytes are rejected (`422`).
- **Maximum size:** `5 MiB` (`5,242,880` bytes); larger uploads are rejected (`413`) without buffering unbounded payloads into memory. Empty files are rejected (`422`).
- **Safe storage keys:** Files are stored under server-generated UUID paths (`crop-id/<user_id>/<uuid><ext>`) via the provider-agnostic `FileStorageBackend` interface (`backend/app/core/storage.py`), never using raw user filenames.

### 2.2 Access Control & Privacy
- **Explicit consent:** Every upload requires `consent_accepted = true` (enforced in UI, API, ORM, and PostgreSQL `CHECK` constraint).
- **Owner/Admin isolation:** Only the uploading user (or an authenticated `admin`) can read a record (`GET /api/v1/crop-identifications/{id}`) or fetch the image (`GET /api/v1/crop-identifications/{id}/image`). Other authenticated users receive `404` so record existence is never leaked.
- **No public exposure:** Images are served with `X-Content-Type-Options: nosniff` and `Cache-Control: private, no-store`, and `storage_key` is never exposed in API payloads.
- **Database defense-in-depth:** `public.crop_identification_requests` has Supabase Row Level Security enabled with no `anon`/`authenticated` policies (ADR 0004).

### 2.3 Retention & Deletion Policy
- **Local/dev environment:** Uploaded files live in `.local_uploads/` (gitignored) and are purged during environment resets.
- **Production target policy (before launch):** Retain uploaded crop images for **90 days** unless the user explicitly opts into an anonymized quality-improvement dataset or deletes the submission earlier. Automated scheduled cleanup must delete both the stored object and null/scrub image references while preserving minimal non-PII audit metadata (`AuditEvent`).

---

## 3. Pluggable Provider Architecture

Any future inference integration (e.g., Gemini Vision API or a fine-tuned open vision classifier) must implement the `CropInferenceProvider` protocol in `backend/app/domains/crop_id/providers.py`:

- Returns a structured `CropInferenceResult` with `processing_status`, `is_fallback`, `provider_name`, `model_version`, `predicted_crop_label`, `confidence_score`, `disclaimer_text`, and optional `error_code` / `error_message`.
- Unexpected runtime failures are caught by the service layer and persisted as honest `failed` records (`error_code = "PROVIDER_ERROR"`) without leaking stack traces or silently inventing a crop label.
- Product, listing, pricing, and order domains have zero coupling to any specific model or vendor SDK.

---

## 4. Future Model Evaluation Plan (Required Before Non-Demo Promotion)

Test fixtures (`DeterministicFixtureCropProvider`) exist **only** for automated software testing and must never be cited as real-world accuracy evidence. Before any real model or Vision API is promoted from demo/beta to production display:

### 4.1 Target Scope & Classes
- Initial target classes align with Kisan Link's canonical `products` taxonomy (harvested produce and common regional field crops: e.g., Tomato, Red Onion, Potato, Spinach, Coriander, Green Chilli, Yelakki Banana, Alphonso Mango, Sona Masoori Rice, Tur Dal) plus an explicit **`uncertain / non-crop`** abstention class.

### 4.2 Data Rights & Evaluation Split
- Document dataset provenance, license/terms, and farmer consent for every image used in evaluation or fine-tuning.
- Maintain a **held-out evaluation set** (minimum 50–100 real-world images per target class + out-of-distribution/non-crop negatives) that is never used during prompt tuning or model training.

### 4.3 Metrics & Confidence Thresholds
- Report macro-F1, per-class precision/recall, top-1 / top-3 accuracy, and **false-positive rate on non-crop / low-quality images**.
- Calibrate a minimum confidence threshold (e.g., `>= 0.75` for high-confidence suggestion; `0.50–0.74` labelled *"Low-confidence suggestion — please verify"*; `< 0.50` returns *"Uncertain — please select crop manually"*).
- Measure end-to-end p95 latency and failure rate under realistic mobile network conditions.

### 4.4 Bias, Coverage Limits & Human Review Path
- Explicitly test and document failure modes across:
  - Lighting (harsher midday glare, dim indoor/mandi lighting, shadows)
  - Camera quality (low-resolution feature/budget Android phones, motion blur)
  - Growth & harvest stages (seedling vs. mature plant vs. harvested/bagged produce)
  - Regional cultivar varieties (e.g., local tomato/banana/rice varieties)
- **Human review path:** Farmers must always be able to override or manually pick the canonical product from Kisan Link's taxonomy (`GET /api/v1/products`) without being blocked by Crop-ID. Low-confidence or flagged predictions can be routed to an optional admin/agronomy review queue in a later phase.

### 4.5 Rollback & Fail-Safe Strategy
- Controlled via environment flag (`CROP_ID_PROVIDER_MODE`).
- If the external API or model worker exceeds latency/error budgets, runs out of quota, or shows accuracy regressions, flipping `CROP_ID_PROVIDER_MODE=unavailable` immediately and safely falls back to `UnavailableCropProvider` with zero downtime to the marketplace.

---

## 5. Stop / Approval Gate

Explicit user approval is required before:
1. Acquiring or downloading training/evaluation datasets;
2. Training, fine-tuning, or deploying an ML model;
3. Connecting a third-party Vision API (e.g., Gemini Vision API) and disclosing third-party image transmission in the consent notice;
4. Changing any UI/API truthfulness label from demo/placeholder to live/verified.
