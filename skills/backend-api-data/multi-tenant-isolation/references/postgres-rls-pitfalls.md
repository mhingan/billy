# PostgreSQL row-level security: setup and pitfalls

Original summary. Confirm behaviour against the documentation for the PostgreSQL major version in use:
row security policies (https://www.postgresql.org/docs/current/ddl-rowsecurity.html),
`CREATE POLICY` (https://www.postgresql.org/docs/current/sql-createpolicy.html),
`set_config` (https://www.postgresql.org/docs/current/functions-admin.html).

## Baseline setup

```sql
-- Roles: migrations run as the owner; the application never does.
CREATE ROLE app_owner NOLOGIN;
CREATE ROLE app_user LOGIN NOBYPASSRLS;          -- password managed outside SQL files

ALTER TABLE invoices OWNER TO app_owner;
GRANT SELECT, INSERT, UPDATE, DELETE ON invoices TO app_user;   -- no TRUNCATE, no REFERENCES

ALTER TABLE invoices ENABLE ROW LEVEL SECURITY;
ALTER TABLE invoices FORCE ROW LEVEL SECURITY;  -- also applies policies to the owner

CREATE POLICY tenant_isolation ON invoices
  USING      (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)
  WITH CHECK (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid);
```

Per transaction, from application code:

```sql
BEGIN;
SELECT set_config('app.tenant_id', $1, true);   -- true = local to this transaction
-- ... tenant queries ...
COMMIT;
```

## Pitfalls

| Pitfall | What happens | Fix |
|---|---|---|
| App connects as superuser | Superusers always bypass RLS | Dedicated login role, not superuser |
| Role has `BYPASSRLS` | Policies ignored silently | `ALTER ROLE app_user NOBYPASSRLS` |
| App role owns the table | Owners bypass RLS unless forced | Separate owner role, or `FORCE ROW LEVEL SECURITY` |
| RLS enabled, no policy | Default deny: zero rows, looks like a bug | Add policies; treat "zero rows" as a context bug signal |
| Session `SET app.tenant_id` with transaction pooling (PgBouncer transaction mode, many proxies) | Next client on that server connection inherits the tenant | `set_config(..., true)` / `SET LOCAL` inside an explicit transaction |
| `SET LOCAL` outside a transaction (autocommit driver/ORM) | Has no lasting effect; PostgreSQL emits a warning; the query runs without context | Open an explicit transaction, or set context in the same transaction as the queries |
| `current_setting('app.tenant_id')` without `missing_ok` | Errors when unset | Use `current_setting(name, true)`; it returns NULL when never set, and may return an empty string after a transaction-local value expired, hence `NULLIF(..., '')` |
| Policy only has `USING` for writes | `USING` doubles as the check for `INSERT`/`UPDATE` when `WITH CHECK` is absent, but per-command policies can leave gaps | Write explicit `WITH CHECK`; test inserting a foreign tenant row |
| Views owned by a privileged role | Views run with the owner's rights by default, so the owner's bypass applies | PostgreSQL 15+: `WITH (security_invoker = true)`; earlier: ensure the view owner is subject to RLS |
| `SECURITY DEFINER` functions | Execute as the function owner, possibly bypassing RLS | Avoid for tenant data, or filter by tenant explicitly and set `search_path` |
| Unique constraints / foreign keys | Integrity checks bypass RLS, so a global unique index on `email` reveals existence in another tenant via a constraint error | Include `tenant_id` in unique keys; composite FKs `(tenant_id, id)` |
| `TRUNCATE` | Not filtered by row policies | Do not grant `TRUNCATE` to the app role |
| Non-leakproof functions in queries | Error messages or timing can leak filtered values in edge cases | Keep policy predicates simple; review custom operators |
| Policy performance | Predicate evaluated per row; non-indexed `tenant_id` forces scans | Lead indexes with `tenant_id`; keep the predicate a plain equality on a stable expression |
| Replicas, logical decoding, `pg_dump` as owner | Exports bypass or ignore policies | Treat exports as cross-tenant operations with their own controls |

## Coverage query

Tables with a `tenant_id` column but RLS disabled or no policy:

```sql
SELECT c.relname,
       c.relrowsecurity  AS rls_enabled,
       c.relforcerowsecurity AS rls_forced,
       count(p.polname)  AS policies
FROM pg_class c
JOIN pg_namespace n ON n.oid = c.relnamespace
JOIN pg_attribute a ON a.attrelid = c.oid AND a.attname = 'tenant_id' AND NOT a.attisdropped
LEFT JOIN pg_policy p ON p.polrelid = c.oid
WHERE c.relkind IN ('r', 'p') AND n.nspname NOT IN ('pg_catalog', 'information_schema')
GROUP BY c.relname, c.relrowsecurity, c.relforcerowsecurity
HAVING NOT c.relrowsecurity OR count(p.polname) = 0
ORDER BY c.relname;
```

Expected result: no rows. Run it in CI against the migrated test database.

## Schema-per-tenant (bridge) notes

- `SET search_path` is session state and has the same pooling hazard as `SET app.tenant_id`; use `SET LOCAL search_path` inside the transaction or schema-qualified names.
- Grant each tenant role access only to its own schema if per-tenant roles are used; a single shared role with access to all schemas reduces isolation to `search_path` correctness.
- Migrations must loop over every schema; record per-schema migration version to detect drift.
