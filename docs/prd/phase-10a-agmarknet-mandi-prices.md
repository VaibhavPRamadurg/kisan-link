# Phase 10A PRD — Official Agmarknet (`data.gov.in`) Daily Mandi Price Integration

**Status:** Complete (Ready for Commit/Push Approval)  
**GitHub Issues:** `#36` (10A.1), `#37` (10A.2), `#38` (10A.3)  
**Database Migration Required:** None (reuses existing `price_sources` and `price_observations` tables)

---

## 1. Objective & Scope

Replace sample-only market pricing with real, official **Government of India Agmarknet daily wholesale mandi prices** via the free **Open Government Data (`data.gov.in`)** API (`resource/9ef84268-d588-465a-a308-a864a43d0070`, Directorate of Marketing & Inspection, Ministry of Agriculture & Farmers Welfare):

- Ingest daily wholesale `min_price`, `modal_price`, and `max_price` (₹/quintal, automatically normalized to ₹/kg via exact integer/Decimal arithmetic).
- Auto-register the official `agmarknet-data-gov-in` (`verified_observed`) price source and record idempotent, deduplicated **`Verified`** observations with full provenance (`market_name`, `district`, `state`, `arrival_date`, `variety`, `grade`).
- Surface real verified mandi references directly inside the Farmer's **Create / Edit Listing** form so farmers can price produce transparently against live government mandi rates.

---

## 2. Deliverables Completed

| Sub-Phase | Issue | Summary | Key Files |
| --- | --- | --- | --- |
| **10A.1** | `#36` | Added `DATA_GOV_IN_API_KEY` & `AGMARKNET_RESOURCE_ID` settings, `HttpAgmarknetClient`, commodity-to-catalog matching, exact `Decimal` quintal→paise conversion, idempotent deduplication, audited Admin sync routes (`/admin/pricing/agmarknet-status`, `/admin/pricing/sync-agmarknet`), `make sync-mandi` CLI, and mocked Pytest suite | `backend/app/core/config.py`, `backend/pyproject.toml`, `backend/app/domains/pricing/{agmarknet,schemas,router}.py`, `backend/app/scripts/sync_agmarknet.py`, `Makefile`, `backend/tests/test_agmarknet_sync.py` |
| **10A.2** | `#37` | Built Admin **Sync live Govt. of India mandi prices** panel (`AgmarknetSyncPanel.tsx`), wholesale min–max/variety/grade strip on `PriceObservationCard.tsx`, and live unit-normalized **Verified Mandi Reference** helper (`FarmerMandiPriceHelper.tsx`) inside `FarmerListingsSection.tsx` | `frontend/src/features/pricing/{types,api,AgmarknetSyncPanel,AdminPricingSection,PriceObservationCard,FarmerMandiPriceHelper}.tsx`, `frontend/src/features/listings/FarmerListingsSection.tsx` |
| **10A.3** | `#38` | Updated `.env.example`, pricing provenance policy, operator runbook, deployment/limitations register, and published Phase 10A PRD | `.env.example`, `docs/pricing-provenance-policy.md`, `docs/release/{operator-runbook,deployment-plan-and-known-limitations}.md`, `docs/prd/phase-10a-agmarknet-mandi-prices.md` |

---

## 3. Enabling Live Agmarknet Mandi Prices Locally

1. Register for a free API key at **https://data.gov.in** (My Account → Generate API Key).
2. Add it to your local `.env` (never commit `.env`):
   ```env
   DATA_GOV_IN_API_KEY=your_data_gov_in_api_key
   ```
3. Restart `make api` and either:
   - Run `make sync-mandi` in your terminal, OR
   - Sign in as Admin (`/admin`) and click **Sync live mandi prices** (optionally filtering by State, District, or Commodity).

---

## 4. Verification Results

- **Backend:** `ruff check .` (0 errors), `ruff format --check .` (116 files), `mypy app` (0 issues across 79 source files), `pytest -q` (**107/107** passed, including live Supabase DB health check).
- **Frontend:** `make frontend-check` (`oxlint` **0 warnings, 0 errors** across 71 files, `tsc -b` 0 errors, `vite build` clean).
- **Playwright:** `npx playwright test --list` — **9 tests in 8 files** discovered cleanly.
