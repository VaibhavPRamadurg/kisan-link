# Phase 12 PRD — Dark/Light Theme, Expressive Typography & Farmer-Friendly Polish

## Goal

Make **Kisan Link** approachable for non-technical farmers and consumers while elevating visual craft for live demonstrations — introducing an earthy Dark/Light theme system, expressive editorial typography, and removing raw internal developer jargon without weakening any `AGENTS.md` truthfulness guarantees.

## Issues Delivered

- **#45 (Phase 12.1):** Dark/Light theme system (`ThemeProvider`, `ThemeToggle`, FOUC-free startup script, `color-scheme` reflection, cross-tab `storage` sync, OS preference listener), Google Fonts (`Fraunces` display serif + `Plus Jakarta Sans` + `Noto Sans` scripts for Kannada, Devanagari, Tamil, Telugu), and Light/Dark semantic palette tokens.
- **#46 (Phase 12.2):** Removed internal jargon (`gemini-4-hydrogen`, `store=False`, `demo-fallback-0.1`, `file signature`, verbose freshness thresholds) from primary farmer/consumer surfaces while keeping clear non-diagnostic, simulated-payment, and price-provenance disclosures intact (with technical provenance tucked cleanly into an expandable **Scan details** disclosure). Upgraded Marketplace Hero with live KPI snapshot cards and completed Dark Mode badge/contrast sweep across all domain modules and all 5 languages.
- **#47 (Phase 12.3):** Aligned `crop-identification.spec.ts` with cleaned farmer-facing copy, added `theme-and-polish.spec.ts` covering Dark/Light toggling & reload persistence, and published this PRD.

## Truthfulness Preservation

- **Crop Photo Scanner:** Never claims disease diagnosis or verified AI accuracy; clearly states preview/unverified suggestion status in plain farmer language while retaining full model/provider provenance in the expandable **Scan details** disclosure and backend audit records.
- **Mandi Prices:** Every observation continues to display source, market, date, verification badge, freshness age, and Agmarknet Min–Modal–Max range.
- **Simulated Payments:** Clearly labelled test checkout with zero real charges and zero stored payment credentials.

## Verification

- `make frontend-check` — `oxlint` (0 warnings, 0 errors), `tsc -b` (strict TypeScript, 100% 5-language key parity), `vite build`.
- `npx playwright test --list` — all E2E specs discovered including `theme-and-polish.spec.ts` and updated `crop-identification.spec.ts`.
- `make backend-check` — `ruff`, `mypy`, `pytest` (107/107 passing).
