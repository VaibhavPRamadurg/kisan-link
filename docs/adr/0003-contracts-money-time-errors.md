# ADR 0003 — Identifiers, money, time, and errors

## Status

Accepted for Phase 0. The INR currency assumption is provisional.

## Decision

- Public primary keys are UUIDs.
- Money is an integer number of minor units plus an ISO 4217 currency code. Floating-point money is not stored or transferred.
- Until you confirm the target region, examples and future seeds assume INR, so the minor unit is the paise.
- Quantities use a decimal amount and an explicit unit code. The unit catalog itself is a Phase 2 decision.
- Stored timestamps are timezone-aware UTC.
- Client errors use the envelope in `docs/api-conventions.md`. Validation responses do not echo submitted values.
- Health is a status document on both 200 and 503, because a caller needs to know whether the database is the part that failed.
- List endpoints will use cursor pagination, default limit 20, maximum 100.

## Why

These rules are product invariants in `AGENTS.md`. Deciding them before identity and catalog work keeps Phase 1 from inventing a second convention.

## Consequences

If the first market is not India, currency examples change. The integer-minor-unit rule stays. Phase 1 should not introduce integer user ids or float prices to save time.
