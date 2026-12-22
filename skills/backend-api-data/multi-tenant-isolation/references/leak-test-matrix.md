# Cross-tenant leak test matrix

Every test uses at least two tenants (A and B) with structurally identical data, so a leak shows up as a wrong id rather than an empty result. Authenticate as a user of tenant A and target tenant B's objects.

## Fixtures

- Two tenants with overlapping natural keys (same invoice numbers, same user emails) to catch lookups by natural key without a tenant predicate.
- Ids that are guessable in test (sequential) even if production uses UUIDs: UUIDs reduce guessing, they do not provide authorization.
- A third "empty" tenant to catch default-tenant fallbacks.

## Matrix

| Surface | Attempt as tenant A | Expected |
|---|---|---|
| `GET /resource/{id_of_B}` | Read B's object | 404, no body fields of B |
| `GET /resource?filter=...` | List / search / export | Only A's ids; totals and facet counts exclude B |
| `PUT/PATCH /resource/{id_of_B}` | Update B's object | 404; B's row unchanged (assert in DB) |
| `DELETE /resource/{id_of_B}` | Delete | 404; row still present |
| `POST /resource` with `tenant_id: B` in body | Create in B | Body tenant ignored or rejected; row created in A or 4xx |
| Nested resources `/a/{id_A}/b/{id_of_B}` | Parent owned, child foreign | 404 |
| Bulk endpoints with mixed ids | Batch of A and B ids | Whole request rejected or B ids skipped and reported |
| File download / presigned URL | Request B's object key | 404; URL never issued |
| Search / vector retrieval | Query terms unique to B's documents | No hits from B |
| Cache | Warm cache as B, then read as A | A gets A's data (key includes tenant) |
| Background job | Enqueue job for A, inspect DB writes | Writes only A's rows; job without tenant fails fast |
| Message consumer | Process A then B messages on one worker | Second message does not see A's context |
| Pooled connection | Transaction as A, then transaction with no context on same connection | No rows visible / error |
| Webhooks and emails | Trigger event in A | Recipients and payloads only from A |
| Error messages | Create duplicate of B's unique value in A | No error revealing B's data exists (tenant-scoped unique keys) |
| Admin / support impersonation | Use cross-tenant role | Allowed only with explicit grant, and audit log entry written |

## Making it systematic

- Generate the endpoint list from the router or OpenAPI document and fail CI when a new endpoint has no cross-tenant test.
- Run the database-level checks (fail-closed with no context, coverage query) as their own test against a real PostgreSQL, connecting as the application role rather than the owner.
- Add a canary: seed tenant B with a unique marker string and assert it never appears in any response, log line or export produced while acting as tenant A.
