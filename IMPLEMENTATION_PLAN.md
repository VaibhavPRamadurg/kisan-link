# Kisan Link — Implementation Plan

## 1. Product charter

Kisan Link is a three-role platform:

- **Farmer:** manages profile/farm information, lists produce, sees trustworthy price intelligence, tries crop identification, receives orders, and participates in feasible delivery coordination.
- **Consumer:** discovers produce, evaluates availability and price context, orders from farmers, chooses delivery where eligible, and completes a clearly simulated payment.
- **Admin:** verifies and moderates users/listings/data, manages operational rules, resolves exceptions, and reviews aggregate analytics.

The product must be honest about data and automation. Crop classification begins with a clearly disclosed demo fallback when no evaluated trained model/data exists. Market price intelligence must distinguish verified observations from estimates. Shared logistics must be constrained by real eligibility rules. Payments are simulated in the initial release.

## 2. Baseline architecture

| Layer | Direction |
| --- | --- |
| Web app | React + Vite + TypeScript + Tailwind CSS |
| API | FastAPI REST/JSON, generated OpenAPI |
| Service/data layer | Python, SQLAlchemy 2.x, Alembic migrations |
| Database | PostgreSQL |
| Domains | auth, users, farmer, consumer, products, crop identification, price intelligence, orders, logistics, payments, notifications, admin, analytics |
| Tests | Pytest for backend; Playwright framework for E2E; frontend lint/type/build and chosen component tests |
| Research | Context7 MCP for current package documentation |

Recommended repository layout after Phase 0 (names may be refined, responsibilities may not):

```text
kisan-link/
  AGENTS.md
  IMPLEMENTATION_PLAN.md
  README.md
  .env.example
  frontend/                 # Vite React TypeScript application
  backend/                  # FastAPI application and Alembic
  docs/                     # ADRs, API/ERD notes, runbooks
  tests/                    # optional cross-service/E2E location
  docker-compose.yml        # local development only, if approved in Phase 0
```

### Shared product invariants

1. Every protected resource has server-side role and ownership authorization.
2. A listing can be ordered only while active/available and must preserve an immutable order-line snapshot at checkout.
3. Inventory changes, order transitions, payment attempts, and delivery assignments are transactional and auditable.
4. Monetary values use integer minor units or `Decimal`; quantities include a unit.
5. A price value always has source/provenance, status, market/location, timestamp, unit, and currency.
6. A crop-ID result always exposes its model/fallback status and does not overstate confidence or accuracy.
7. An order enters shared delivery only when capacity, geographic area/route, time window, handling compatibility, and order status permit it.
8. Simulated payment records never store real payment credentials and are labelled simulated in API and UI.

## 3. Delivery phases

Each phase has a deliberate stop gate. Complete the acceptance criteria and share the handoff before asking to advance. Do not begin the next phase merely because its work is obvious.

### Phase 0 — Foundation, architecture, and contracts

**Scope**

- Create the local project/repository structure only after the user explicitly authorizes it.
- Initialize the React/Vite/TypeScript/Tailwind and FastAPI/SQLAlchemy/Alembic/PostgreSQL development foundations.
- Establish configuration, formatting/lint/type/test commands, environment examples, basic health endpoint, and a non-secret local database path.
- Document role matrix, preliminary ERD/data model, API conventions, error envelope, pagination/filter conventions, money/units/time rules, and domain boundaries.
- Create a lightweight ADR log for meaningful architecture decisions.
- Do not build role dashboards, product features, AI inference, checkout, external integrations, real payments, or deployment.

**Deliverables**

- Project skeleton with frontend and backend independently runnable.
- PostgreSQL and Alembic bootstrap, initial empty/baseline migration policy, and safe local setup instructions.
- `README.md`, `.env.example`, architecture/ERD/API notes, and test/lint/typecheck scripts.
- Initial OpenAPI conventions and role-permission matrix, even if feature endpoints are deferred.
- CI proposal/configuration only if the user approves repository setup; no remote publication by default.

**Acceptance criteria**

- A new developer can follow the README to start frontend, backend, and local PostgreSQL without secrets.
- Frontend typecheck/lint/build and backend lint/typecheck (if selected) plus Pytest smoke test pass.
- Alembic can generate/apply a harmless baseline migration against an empty local database.
- Architecture notes name all domains and explain cross-domain dependencies.
- No feature flow, external service, model, payment gateway, or remote repository has been silently created.

**Tests/checks**

- Run frontend install/lint/typecheck/build and backend dependency/test checks using the chosen tooling.
- Run health endpoint smoke test and migration upgrade on a disposable local database.
- Review `.gitignore`, `.env.example`, and output for secrets or generated noise.

**Stop/approval gate**

Ask approval before creating the remote GitHub repository, committing/pushing, or starting Phase 1. Present the architecture decisions, ERD, commands/results, and any dependency choices first.

---

### Phase 1 — Identity, roles, and user foundations

**Scope**

- Implement auth foundations, password policy/storage, session/token approach, farmer/consumer/admin roles, profile basics, and server-side authorization.
- Implement basic frontend session handling, protected routes, role-aware navigation, and accessible auth/profile screens.
- Add audit events for sensitive admin/identity changes where appropriate.

**Deliverables**

- User, role, profile, and address model/migrations.
- Register/login/logout/refresh-or-equivalent APIs with documented error behavior.
- Role permission matrix made executable through dependencies/policies.
- Seed strategy for non-production demo users that cannot accidentally run in production.

**Acceptance criteria**

- Each role can access only its allowed protected endpoints and routes; attempts to access another user’s records fail safely.
- Passwords are never logged or returned; auth failures use safe messages.
- Farmer and consumer profiles can be created/updated by their owner; admin changes are audited.
- User-visible loading/error/unauthorized states exist.

**Tests**

- Pytest for registration, login, duplicate identity, invalid credentials, role restrictions, ownership checks, and profile validation.
- Frontend type/lint/build; Playwright framework test for auth journey when the runnable app is available.

**Stop/approval gate**

Review auth strategy, data fields, and test evidence before starting product/catalog work.

---

### Phase 2 — Produce catalog and farmer listing lifecycle

**Scope**

- Implement products/produce taxonomy, farmer listings, units, quantity/inventory, availability, quality descriptors, optional media abstraction, and moderation statuses.
- Build farmer workflows to create, edit, pause, and view listings; build consumer browse/read-only listing views.

**Deliverables**

- Product/listing/inventory migrations and API contracts.
- Listing query/filter/sort/pagination APIs.
- Farmer listing management UI and consumer discovery/listing detail UI.
- Admin moderation hooks/statuses, without broad admin dashboard polish.

**Acceptance criteria**

- Farmers can modify only their listings; inactive/unapproved/unavailable listings cannot be purchased.
- Quantity and units are explicit and validated; no negative inventory.
- Consumer browsing does not expose private farmer data.
- Listing status changes are auditable and rendered clearly.

**Tests**

- API/service tests for ownership, stock/quantity validation, status filtering, pagination, and moderation transition rules.
- E2E: farmer creates/pauses a listing; consumer sees only eligible listings.

**Stop/approval gate**

Review final listing data fields, units, media storage decision, and moderation rules before building intelligence/order features.

---

### Phase 3 — Price intelligence with provenance

**Scope**

- Model market price observations, source metadata, crop/product mapping, market/location, timestamp, units, currency, freshness, and verification status.
- Build read APIs/UI that label verified observations, estimates, stale/unavailable values, and demo data correctly.
- Add an estimate interface only if it records its inputs/method/version/confidence and never overwrites verified observations.

**Deliverables**

- Price/source/observation schema and query APIs.
- Admin/authorized data-ingestion workflow appropriate to the approved data source (manual seed/import initially is acceptable).
- Farmer/consumer price views with source and freshness disclosures.
- Documentation for source verification and stale-data policy.

**Acceptance criteria**

- Every displayed price shows its status, source, market/location, timestamp, currency, and unit.
- Verified and estimated prices are visually and semantically distinct.
- Missing/stale data produces an honest unavailable/stale state rather than a fabricated number.
- Data ingestion is auditable and restricted to authorized roles/processes.

**Tests**

- Tests for unit normalization, provenance requirements, freshness labels, authorization, filtering, and estimate-versus-verified rendering/API behavior.
- E2E: user can inspect a price’s source/status; no result is presented as verified when it is not.

**Stop/approval gate**

Before connecting any external market source or paid data service, request explicit approval with source, license/terms, update cadence, cost, reliability, and fallback behavior.

---

### Phase 4 — Crop identification foundation

**Scope**

- Implement crop image upload validation/storage abstraction, inference-provider interface, result/provenance record, and truthful UI states.
- Start with a demo fallback only when no trained/evaluated model and dataset are approved. Optionally support a deterministic, clearly labeled fixture mode for tests.
- Do not make pest/disease claims or agricultural treatment recommendations unless separately scoped and validated.

**Deliverables**

- Image intake constraints (type/size), safe storage abstraction, retention policy note, and authenticated ownership rules.
- Inference service contract with model version, confidence, processing status, error state, and fallback flag.
- Crop-ID UI with consent/privacy notice and plainly visible demo/unavailable disclosure.
- Evaluation plan describing data, metrics, classes, thresholds, bias/coverage limits, and human review path for a future model.

**Acceptance criteria**

- No output claims accuracy or live AI capability without supporting model/evaluation evidence.
- Fallback output is unmistakably demo/placeholder and cannot be confused with verified diagnosis.
- Uploaded images are access-controlled and invalid/oversized files are rejected safely.
- A real model can be added by implementing the provider contract, not rewriting order/product code.

**Tests**

- Tests for upload validation, authorization, provider success/failure/fallback, result provenance, and truthful UI/API labels.
- Test fixtures must not be described as real-world performance evidence.

**Stop/approval gate**

Require approval before acquiring data, training/deploying a model, connecting a model API, or displaying a result as non-demo. Present data rights, evaluation evidence, costs, privacy, and rollback approach.

---

### Phase 5 — Cart, orders, and simulated payments

**Scope**

- Implement cart, checkout validation, immutable order lines, inventory reservation/deduction strategy, order state machine, cancellation policy, and simulated payments.
- Make consumer/farmer/admin order views consistent with authorized visibility.

**Deliverables**

- Cart/order/payment schemas, migrations, endpoints, services, and audit records.
- Explicit state diagrams for order and payment lifecycle.
- Consumer checkout/order history; farmer fulfillment view; admin operational view.
- Simulated payment intent/attempt/receipt flow labelled in UI/API/docs.

**Acceptance criteria**

- Checkout is transactional; overselling and double-submission are prevented or safely idempotent.
- Price, title, unit, seller, and quantity snapshots survive later listing changes.
- Payment state never implies real funds moved. No sensitive payment instrument data is accepted/stored.
- Only valid, authorized transitions occur; cancellations/restocks follow documented rules.

**Tests**

- Pytest for stock race/insufficient stock behavior, idempotency, role/ownership checks, state machine rules, money rounding, and simulated payment transitions.
- E2E: consumer places simulated order; farmer sees it; prohibited transitions fail.

**Stop/approval gate**

Review order/payment state machines and data retention before logistics. A real payment provider is out of scope without a new approved security/integration phase.

---

### Phase 6 — Logistics and shared-delivery feasibility

**Scope**

- Implement addresses/service areas, delivery time windows, capacity, handling constraints, delivery batches/routes, assignment operations, and clear tracking/statuses.
- Use a transparent eligibility engine for shared delivery; no opaque “optimized” claims unless an actual optimizer is evaluated.

**Deliverables**

- Logistics schema/API and admin operations interfaces.
- Written feasibility rules: service area/route, pickup/delivery windows, capacity/weight/volume, product handling compatibility, order state, and assignment locks.
- Consumer and farmer delivery status views; admin batch management.

**Acceptance criteria**

- An ineligible order cannot be assigned to shared delivery.
- Assignments cannot exceed capacity or conflict with windows/handling rules.
- Each status shows whether delivery is requested, eligible, assigned, dispatched, delivered, failed, or unavailable—without false certainty.
- Reassignment/cancellation leaves a traceable audit history.

**Tests**

- Tests for each feasibility constraint, boundary capacity, conflicting windows, address/area restrictions, state transitions, and unauthorized assignment.
- E2E: eligible orders can be batched; intentionally incompatible orders are rejected with a useful reason.

**Stop/approval gate**

Review logistics rules, manual operations needs, and any prospective map/routing/delivery-provider integration before enabling external services.

---

### Phase 7 — Notifications, administration, and analytics

**Scope**

- Add notification preferences, templates, in-app notifications, delivery attempt records, admin moderation/verification tools, audit search, and privacy-aware aggregate analytics.
- Keep external email/SMS/push integrations optional and disabled unless approved.

**Deliverables**

- Notification data model/service with in-app baseline and provider abstraction.
- Admin screens/API for users, listings, price records, orders/logistics exceptions, and audit events.
- Analytics definitions and dashboards limited to authorized aggregate metrics.

**Acceptance criteria**

- Notifications respect preferences and do not claim delivery via an unconfigured external channel.
- Admin actions are authorized, auditable, and do not expose data beyond operational need.
- Analytics metrics have documented definitions and exclude unnecessary personal detail.

**Tests**

- Tests for preference enforcement, templating, authorization, audit events, and analytic aggregation boundaries.
- E2E: admin moderates a listing and an in-app notification is visible to the authorized recipient.

**Stop/approval gate**

Require approval for any external messaging provider, production sender identity, paid plan, or broadened analytics collection.

---

### Phase 8 — End-to-end hardening and release readiness

**Scope**

- Complete critical journey E2E coverage, security/privacy review, accessibility checks, performance/query review, observability, backup/restore plan, deployment design, and operator documentation.
- Fix verified gaps from test runs; do not add major new features here.

**Deliverables**

- Release checklist, known-limitations document, runbook, incident/rollback outline, migration/backup restore procedure, and environment configuration guide.
- E2E suite for core role journeys, accessibility review results, and test evidence.
- Deployment plan only; actual deployment requires explicit approval.

**Acceptance criteria**

- Critical journeys pass under documented local/staging conditions.
- No secrets are committed; configuration is reproducible; migrations have an upgrade/rollback assessment.
- Truthfulness disclosures remain visible in crop-ID, price, logistics, and payment flows.
- Known limitations and unsupported scenarios are documented for operators and users.

**Tests**

- Full selected test suite, Playwright E2E suite, dependency/security checks approved for the project, and manual accessibility smoke review.

**Stop/approval gate**

Present release evidence and deployment plan. Do not deploy, publish, tag, create a release, or push unless the user explicitly authorizes the exact operation.

## 4. Test strategy across all phases

| Test layer | Purpose |
| --- | --- |
| Unit | Validate domain services, state transitions, calculations, validators, and fallbacks in isolation |
| API/integration | Validate routers, auth, database constraints, transactions, migrations, filtering, and error contracts |
| Frontend component | Validate key states and accessible user interactions where the chosen toolchain supports it |
| E2E (Playwright) | Validate critical multi-role journeys against a running application |
| Manual review | Verify disclosures, accessibility, visual status clarity, and operations flows that automation cannot fully judge |

The Playwright **MCP tools** are currently unavailable. Treat that only as a limitation on MCP-driven browser control; it does not forbid adding or running the Playwright test framework. Do not stop development waiting for the MCP connection.

## 5. Required handoff after every phase

Use this template in the phase PR/notes/chat handoff:

```text
Phase: <number and name>
Status: <complete / incomplete / blocked pending decision>

What changed:
- <modules/files/migrations>

Contracts and decisions:
- <endpoints, models, ADRs, assumptions>

Verification:
- <command> — <pass/fail/not run and why>

Truthfulness and security notes:
- <price/crop/logistics/payment labels, data source/model/provider status>

Known limitations / follow-ups:
- <items>

Next gate:
- <approval required before next phase>

Git status:
- <changed/untracked files; no commit/push unless explicitly approved>
```

## 6. GitHub governance

- Do not create a repository during this documentation task.
- When Phase 0 later begins, creating a GitHub repository still requires explicit user approval.
- ChatGPT may prepare/review commits and pushes only when the user explicitly asks and after reviewing the diff and tests.
- Coding agents must never push, publish, deploy, merge, tag, or release on their own.

## 7. Decisions to obtain before implementation expands

Ask the user rather than assume when the active phase reaches any of these:

- target region/language/currency and initial produce categories;
- identity verification policy and data retention requirements;
- market-price source, licensing, verification definition, and update cadence;
- image storage provider, retention, consent, trained model/data, and evaluation standard;
- delivery geography, capacity definition, handling requirements, and dispatch operator workflow;
- real payment provider and regulatory/security requirements;
- notification channels and sender identities;
- deployment platform, environments, domains, monitoring, and backup ownership.
