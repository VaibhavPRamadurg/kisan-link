# Price Intelligence — Source Verification & Stale-Data Policy

This document defines the truthfulness, provenance, freshness, unit-normalization, and governance rules for Kisan Link's **Price Intelligence** domain (Phase 3).

---

## 1. Core Truthfulness Principles

1. **Every displayed price carries explicit provenance.**
   Every API response and UI card must visibly show:
   - Verification status (`Verified market price`, `Unverified report`, `Estimated (not verified)`, or `Demo sample (non-production)`)
   - Freshness status (`Fresh`, `Stale`, or `Unavailable`)
   - Source name and kind
   - Market/mandi name, district, and state
   - Observation timestamp (stored in UTC; localized for display)
   - Currency (ISO-4217 3-letter code, default `INR`) and produce unit (`kg`, `g`, `quintal`, `bunch`, `piece`, `crate`)
2. **Never fabricate a price.**
   When no observations exist for a produce item (or location filter), the API returns `overall_status = "unavailable"` with `null` observation slots and an explicit `availability_note`, and the UI renders an honest unavailable state.
3. **Estimates never overwrite verified observations.**
   `price_observations` is append-only. Verified observations, estimates, unverified reports, and demo samples are stored as distinct rows and returned in separate summary slots (`latest_verified`, `latest_estimate`, `latest_unverified_or_demo`).

---

## 2. Source Kinds & Verification Compatibility

| `source_kind` | Intended Use | Allowed `verification_status` values |
| --- | --- | --- |
| `verified_observed` | Approved, verifiable external or institutional market feed (e.g., Phase 10A official Agmarknet / data.gov.in daily mandi sync) | `verified`, `unverified` |
| `manual` | Admin-entered official bulletin (e.g., APMC yard slip) | `verified`, `unverified`, `estimated`, `demo` |
| `estimated` | Automated or manual estimation model | **`estimated` only** (server rejects `verified`) |
| `demo` | Non-production sample data for local development/testing | **`demo` only** (server rejects `verified`) |

Server-side guards in `backend/app/domains/pricing/service.py` reject any attempt to label a `demo` or `estimated` source observation as `verified` with HTTP `422`.

---

## 3. Estimate Provenance Requirements

Any observation with `verification_status = "estimated"` (whether submitted via admin ingestion or through `PriceEstimator` / `record_price_estimate`) **must** include:

- `estimate_method`: identifier of the calculation method (e.g. `median_7d`)
- `estimate_version`: version string of the algorithm/parameters
- `confidence_score`: `Decimal` in `[0.000, 1.000]`
- `input_summary`: non-empty JSON object summarizing inputs (e.g. `{"window_days": 7, "sample_count": 5}`)

These requirements are enforced at three layers: Pydantic schema validation, SQLAlchemy model constraints, and PostgreSQL `CHECK` constraints (`ck_price_observations_estimate_requires_provenance`).

---

## 4. Freshness & Stale-Data Thresholds

- **Default freshness window:** `48 hours` (`DEFAULT_STALE_AFTER_HOURS = 48`).
- **Per-source override:** Each `PriceSource` defines `default_stale_after_hours` (`1..720`), which can also be overridden per observation.
- **Classification (`compute_freshness`):**
  - `observed_at` is missing → `unavailable`
  - `now - observed_at <= stale_after_hours` → `fresh`
  - `now - observed_at > stale_after_hours` → `stale`
- **Future timestamps:** Observations with `observed_at` more than 5 minutes in the future are rejected (`422`) to prevent backdated/fabricated future quotes.

---

## 5. Unit Normalization Policy

- Prices are stored as strictly positive integer minor units (`price_minor > 0`, e.g. paise for `INR`) using exact `Decimal` arithmetic — never binary floating point.
- Exact weight conversions are supported between `g`, `kg`, and `quintal` (`1 quintal = 100 kg = 100,000 g`).
- When a caller requests `display_unit`, the API returns `display_price_minor` and `display_unit` **alongside** the original `price_minor` and `unit` so the original reported quote is never hidden.
- Count/container units (`bunch`, `piece`, `crate`) are **never** converted to weight units without produce-specific packaging weights; incompatible requests leave `display_price_minor = null` instead of guessing.

---

## 6. Authorization, Audit Trail & Non-Production Seeding

- Only authenticated `admin` users (`require_roles(UserRole.ADMIN)`) may create price sources or ingest price observations.
- Every admin source creation (`price_source.created`) and observation ingestion (`price_observation.created`) records an immutable `AuditEvent`.
- `backend/app/scripts/seed_dev.py` (`seed_demo_prices`) strictly refuses to run when `APP_ENV=production` and **never** seeds `verified` observations — only clearly labelled `demo` and `estimated` sample rows.

---

## 7. External Market Data Feed Approval Gate

Currently, Kisan Link operates exclusively on admin-ingested observations and clearly labelled non-production demo seed data. **No external or live market feed is connected.**

Before connecting any third-party or paid market data source (for example Agmarknet, e-NAM, or a commercial agri-price API), explicit user approval is required with a written proposal covering:

1. **Source & provider** (organization, endpoint/format, geographic coverage)
2. **License & terms of use** (redistribution/display rights, attribution requirements)
3. **Update cadence & staleness window** (how `default_stale_after_hours` should be set)
4. **Cost & rate limits** (free tier vs. paid plan, caching strategy)
5. **Reliability & failure handling** (downtime behavior, stale fallback, no fabricated fill-ins)
6. **Security & credential handling** (environment variables, secret management, no keys in repo)
