# Accessibility Audit & Truthfulness Disclosure Review (Phase 8.2)

This document records the Phase 8.2 accessibility audit, frontend hardening fixes, and product truthfulness disclosure review across the Kisan Link React frontend.

## 1. Audit Scope

Files reviewed across the frontend shell, pages, and domain modules:

- Shell & styling: `frontend/index.html`, `frontend/src/index.css`, `frontend/src/components/AppShell.tsx`, `frontend/src/App.tsx`, `frontend/src/components/HealthPanel.tsx`
- Auth & profile: `frontend/src/features/auth/{LoginPage,RegisterPage,ProtectedRoute,UnauthorizedPage}.tsx`, `frontend/src/features/users/{ProfilePage,AddressBookSection}.tsx`, `frontend/src/features/workspaces/RoleWorkspacePage.tsx`
- Domain modules:
  - Listings & moderation (`frontend/src/features/listings/`)
  - Price intelligence (`frontend/src/features/pricing/`)
  - Crop identification (`frontend/src/features/cropId/`)
  - Orders & simulated payments (`frontend/src/features/orders/`)
  - Logistics & shared delivery (`frontend/src/features/logistics/`)
  - Notifications & analytics (`frontend/src/features/notifications/`, `frontend/src/features/analytics/`)

## 2. Automated & Static Accessibility Checks

| Check | Result | Evidence / Notes |
| --- | --- | --- |
| Document language & title | **Pass** | `<html lang="en">` and `<title>Kisan Link</title>` in `frontend/index.html` |
| Skip-to-main-content link | **Fixed in 8.2** | Added keyboard-focusable `<a href="#main-content" className="sr-only focus:not-sr-only ...">Skip to main content</a>` in `AppShell.tsx` targeting `<main id="main-content" tabIndex={-1}>` |
| Semantic landmarks | **Pass** | Single `<header>`, `<nav aria-label="Primary navigation">`, `<main id="main-content">`, `<footer>`, and `<section aria-labelledby="...">` across all role panels |
| Visible focus indicator | **Pass** | Global `:focus-visible { outline: 2px solid var(--color-field); outline-offset: 3px; }` in `frontend/src/index.css` |
| Form labels & accessible names | **Pass** | Static AST/regex scan across all `.tsx` files confirmed 0 `<input>`, `<select>`, or `<textarea>` controls missing `id`/`aria-label`/`aria-labelledby` |
| Semantic interactive controls | **Pass** | Static scan confirmed 0 click handlers attached to non-interactive `<div>`, `<span>`, `<li>`, or `<p>` elements |
| Live announcements & errors | **Pass** | Form errors use `role="alert"`; async feedback and status updates use `aria-live="polite"` or `role="status"` |
| Non-color-only status cues | **Pass** | All badges (verification status, freshness, order status, simulated payment status, delivery status, crop-ID fallback status) include explicit text labels alongside color styles |

## 3. Truthfulness Disclosure Verification

Every non-negotiable truthfulness rule in `AGENTS.md` was verified in the rendered UI copy:

1. **Crop Identification (`CropIdentificationSection.tsx`)**
   - Heading explicitly states `Crop identification (demo foundation)`.
   - Banner discloses: *"Outputs returned right now are clearly labelled demo placeholders or unavailable states."*
   - Explicit user consent checkbox is required before uploading, acknowledging that current outputs are demo/fallback placeholders and not an agronomic diagnosis.
2. **Price Intelligence (`PriceObservationCard.tsx`, `AdminPricingSection.tsx`, `ListingPriceContext.tsx`)**
   - Every observation renders explicit verification status badge (`Verified`, `Estimated`, `Manual`, `Demo`), freshness badge with exact age in hours and stale threshold, source name, market/district/state, observed timestamp, unit, and currency.
   - Estimated prices display a dedicated callout: *"Estimate provenance (not a verified market quote)"* with method, version, and confidence score.
3. **Shared Logistics (`AdminLogisticsSection.tsx`, `OrderDeliveryStatus.tsx`)**
   - Admin section explicitly states orders can join a shared-delivery batch only after passing all 6 transparent feasibility checks.
   - Order delivery badges distinguish `Unassigned` from confirmed batch assignment and show the exact batch code, route label, status summary, and delivery window only when assigned.
4. **Simulated Payments (`ConsumerOrdersSection.tsx`, `ListingDetailPage.tsx`)**
   - Checkout and order panels display *"Simulated payments only — no real money moves"*.
   - Receipts explicitly show `Simulated Receipt: <code > (no real charge)` and no card, UPI, or bank credential inputs exist anywhere in the UI.
5. **Notifications & External Integrations (`NotificationsInboxSection.tsx`, `AppShell.tsx`, `App.tsx`, `RoleWorkspacePage.tsx`)**
   - Notification inbox states: *"In-app notifications are active. External email and SMS providers are disabled."*
   - **Fixed in 8.2:** Updated stale Phase 0/1 copy in `frontend/index.html`, `AppShell.tsx` footer, `App.tsx` status page (`Release 1 truthfulness boundaries`), and `RoleWorkspacePage.tsx` (`Included Release 1 modules for this role`) so no page contradicts the current Release 1 product state.

## 4. Verification & Manual Smoke-Test Checklist

- **Automated frontend checks run:** `make frontend-check` (TypeScript strict `tsc -b`, `oxlint`, Vite production `build`) and `cd frontend && npx playwright test --list`.
- **Manual browser verification pending live dev environment:**
  - Tab through header navigation and confirm `Skip to main content` appears on first Tab press and moves focus to `<main id="main-content">`.
  - Verify keyboard-only submission and error announcement on `/login`, `/register`, `/profile`, and role workspaces.
  - Verify 320px mobile viewport layout across `AppShell`, catalog filters, cart/checkout, and admin tables.
