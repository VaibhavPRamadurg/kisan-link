# API conventions

The API is JSON over HTTP. FastAPI publishes the live contract at `/openapi.json` and `/docs`. Paths for product features use `/api/v1/<domain>/...`.

## Current routes

| Method | Path | Auth | Success | Notes |
| --- | --- | --- | --- | --- |
| GET | `/api/v1/health` | Public | 200 | 503 when the process is up and PostgreSQL does not answer |

Health is the exception to the error envelope. Both 200 and 503 return:

```json
{
  "status": "ok",
  "service": "kisan-link-api",
  "environment": "local",
  "database": "ok",
  "version": "0.1.0"
}
```

`status` is `ok` or `degraded`. `database` is `ok` or `unavailable`. `environment` is `local`, `test`, or `production`. The body never includes the database URL.

## Error envelope

Every other expected error uses:

```json
{
  "error": {
    "code": "validation_error",
    "message": "Request validation failed.",
    "details": [
      {
        "loc": "body.email",
        "message": "Field required",
        "type": "missing"
      }
    ]
  }
}
```

| HTTP | `code` | When |
| --- | --- | --- |
| 400 | `http_error` | The request was understood and rejected, until a domain code replaces it |
| 401 | `unauthenticated` | Missing or invalid credentials. Added with Phase 1 |
| 403 | `forbidden` | Authenticated, not allowed |
| 404 | `not_found` | Unknown route or hidden resource |
| 409 | `conflict` | Uniqueness or illegal state transition |
| 422 | `validation_error` | Schema validation failed |
| 500 | `internal_error` | Unexpected failure. Message is generic |

Validation details include location, message, and type. They do not include the submitted value. Responses must not echo passwords, tokens, or payment instrument data.

Unknown resources and resources the caller must not know about both use `not_found` when revealing existence would leak private data. Ownership failures that can be shown to the owner use `forbidden`.

## Lists, filters, and sorting

List routes added later are paginated. The default page size is 20 and the maximum is 100. Clients pass `limit` and `cursor`. The response includes `items` and `next_cursor`. `next_cursor` is `null` on the last page. Offset pagination is not the default.

Sorting uses one `sort` value. A leading `-` means descending, for example `sort=-created_at`. Unrecognized sort fields are a validation error. Filters are explicit query parameters, not a generic query language.

## Money, quantities, and time

- Money fields are integers in minor units plus a currency code, for example `{ "amount_minor": 2500, "currency": "INR" }`. The working currency assumption is INR until you confirm the target region.
- Quantities are `{ "amount": "1.500", "unit": "kg" }`. The amount is a decimal string, not a JSON float.
- Timestamps are ISO-8601 UTC, such as `2026-12-02T09:30:00Z`.

## Status vocabulary

Later responses that carry a price, crop-identification result, delivery, or payment must include a plain-language status. Allowed kinds include `verified`, `estimated`, `stale`, `unavailable`, `demo`, and `simulated`. A client must be able to tell these apart without reading a tooltip.

## Changes

Breaking changes to a released contract require a new version prefix or an explicit decision recorded in an ADR. Phase 0 has no consumers beyond the local web shell, so the health document can still be adjusted before Phase 1 if review finds a problem.
