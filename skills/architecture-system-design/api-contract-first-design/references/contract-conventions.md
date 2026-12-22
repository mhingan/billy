# Contract conventions

House defaults to propose when the repository has none. Stay consistent with existing conventions when they exist.

## Problem Details (RFC 9457)

Media type `application/problem+json`. Members:

| Member | Meaning | Rule |
|---|---|---|
| `type` | URI identifying the problem class | Stable, documented, resolvable if possible. Clients branch on this. `about:blank` only when the status code says everything. |
| `title` | Short human summary of the class | Same for every occurrence of a `type`. |
| `status` | HTTP status code | Must match the response status. |
| `detail` | Occurrence-specific explanation | Human-readable; never parsed by clients; no internals. |
| `instance` | URI for this occurrence | Optional; often a request or trace ID reference. |
| extensions | e.g. `errors`, `retryable`, `balance` | Document each in the schema. |

Example validation error:

```json
{
  "type": "https://api.example.com/problems/validation-failed",
  "title": "Request validation failed",
  "status": 422,
  "detail": "2 fields are invalid.",
  "errors": [
    {"pointer": "/items/0/quantity", "detail": "must be >= 1"},
    {"pointer": "/currency", "detail": "unsupported value"}
  ]
}
```

Reusable OpenAPI component:

```yaml
components:
  schemas:
    Problem:
      type: object
      required: [type, title, status]
      properties:
        type: {type: string, format: uri-reference}
        title: {type: string}
        status: {type: integer, minimum: 100, maximum: 599}
        detail: {type: string}
        instance: {type: string, format: uri-reference}
  responses:
    Problem:
      description: Error
      content:
        application/problem+json:
          schema: {$ref: '#/components/schemas/Problem'}
```

## Status code guide

| Situation | Status |
|---|---|
| Malformed JSON, wrong types | 400 |
| Missing/invalid credentials | 401 (with `WWW-Authenticate`) |
| Authenticated but not allowed | 403 (or 404 to avoid disclosing existence) |
| Resource not found | 404 |
| State conflict, duplicate unique value, idempotency key reused with different body | 409 (some APIs use 422 for key misuse; pick one and document) |
| `If-Match` precondition failed | 412 |
| Semantically invalid input | 422 |
| Rate limited | 429 with `Retry-After` |
| Dependency down, overload | 503 with `Retry-After` when known |

## Cursor pagination

Request: `?limit=50&cursor=<opaque>`. Response:

```json
{"data": [...], "next_cursor": "eyJrIjpbIjIwMjYtMDEtMDFUMDA6MDA6MDBaIiwiYTEiXX0", "has_more": true}
```

- The cursor encodes the last item's sort key plus a unique tiebreaker (e.g. `(created_at, id)`); the server queries `WHERE (created_at, id) < (:ts, :id) ORDER BY created_at DESC, id DESC LIMIT :limit + 1`.
- Treat cursors as opaque; sign or encrypt them if they contain anything a client should not tamper with. Bind them to the filter and sort parameters; reject a cursor reused with different filters (400).
- Declare `limit` default and `maximum` in the schema.
- Return `next_cursor: null` (or omit) on the last page; do not require clients to detect an empty page.

## Naming and types

- One casing for JSON properties across the API (snake_case or camelCase); path segments plural nouns.
- IDs are strings even if numeric today. Optionally prefix by type (`ord_...`) to make misuse visible.
- Timestamps RFC 3339 with offset (`Z`); dates without time as `format: date`.
- Enums in responses are open: document that new values may appear and clients must handle unknowns.
- Booleans that may later need a third state should be enums from the start.

## Concurrency and idempotency headers

- `ETag` on reads of mutable resources; `If-Match` required on `PUT`/`PATCH` where lost updates matter (412 on mismatch, 428 if missing and required).
- `Idempotency-Key` on `POST` creates and payment-like actions; document key scope, retention and the response on reuse with a different payload.
