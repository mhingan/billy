---
name: multi-tenant-isolation
description: Design, review and test tenant isolation in shared SaaS systems - silo/pool/bridge models, tenant context propagation, PostgreSQL row-level security pitfalls and tenant-scoped caches, queues, search and storage. Use when data from several customers shares infrastructure.
license: MIT
metadata:
  title: Multi-Tenant Isolation
  version: "0.1.0"
  status: experimental
  tags: multi-tenancy, saas, postgresql, row-level-security, isolation, authorization
  tested-with: claude-code
---

# Multi-Tenant Isolation

## Purpose

A cross-tenant leak is usually not one missing `WHERE` clause; it is a context that was never set, set on the wrong connection, inherited from the previous request, or silently bypassed because the database role owns the table. This Skill makes the isolation boundary explicit, places a fail-closed control at every layer that stores or moves tenant data, and proves the boundary with tests that try to cross it.

## When to use

- Choosing or reviewing a tenancy model (database per tenant, schema per tenant, shared tables with a tenant column).
- Adding PostgreSQL row-level security (RLS), or debugging why RLS "does nothing" or returns zero rows.
- Reviewing code paths that carry tenant identity: HTTP middleware, background jobs, message consumers, cron, admin tools, data exports.
- Scoping cache keys, queue topics, search indices, object storage prefixes or encryption keys per tenant.
- Investigating a suspected cross-tenant data exposure or a noisy-neighbour incident.

Do not use for: per-user authorization rules inside one tenant (use `authorization-policy-design`), generic API authorization review (use `owasp-api-security`), cache invalidation design (use `caching-strategy-design`), or migrating the tenant column into an existing schema (use `database-schema-evolution` for the migration mechanics).

## Scope and boundaries

In scope: isolation model selection, tenant identity source and propagation, database enforcement (RLS, schema, database), tenant scoping of every secondary store, resource fairness controls, cross-tenant leak tests.
Out of scope: identity provider configuration, billing/plan logic, legal data-residency decisions (record them as constraints; do not decide them), running anything against production tenants.

## Preconditions

Inspect before proposing anything:

1. **Tenant identity source**: where the tenant id comes from (token claim, subdomain, path, header, API key lookup) and whether a client can choose it. A tenant id taken from a request body or unauthenticated header is attacker-controlled.
2. **Current model**: per table, does it carry `tenant_id`? Are there global tables (plans, feature flags) and cross-tenant tables (partner/reseller links)?
3. **Database roles**: which role the application connects as, who owns the tables, and role attributes: `SELECT rolname, rolsuper, rolbypassrls FROM pg_roles;` and `SELECT tablename, tableowner, rowsecurity FROM pg_tables WHERE schemaname = 'public';`. Do not print passwords or DSNs found in config.
4. **Connection pooling**: application pool (HikariCP, SQLAlchemy, pgx) and external pooler (PgBouncer, RDS Proxy, Supavisor) with its pooling mode (session vs transaction). This decides how tenant context may be set.
5. **Every non-request entry point**: workers, schedulers, consumers, migrations, admin consoles, support tooling, analytics exports. These are where context is most often missing.
6. **Secondary stores**: caches, queues, search, object storage, CDN, logs, analytics, vector stores. List them all; each needs its own scoping answer.

## Workflow

1. **Write the isolation contract** in one paragraph: what a tenant is, which resources are tenant-owned, which are global, which roles may cross tenants (support, billing) and how that crossing is audited.
2. **Choose the model per data class** with the decision table below. Mixed models are normal: pool for most tenants, silo for regulated or very large ones ("bridge").
3. **Fix the tenant identity source**: derive the tenant id server-side from the authenticated principal. Never trust a client-supplied tenant id without checking the principal's membership of that tenant.
4. **Propagate context explicitly**: one request-scoped context object (e.g. Python `contextvars`, Java request scope, Go `context.Context`, Node `AsyncLocalStorage`). Jobs and messages carry `tenant_id` in the envelope and the consumer re-establishes context from it, then clears it in a `finally` block. Thread-locals in thread pools and async executors leak between tasks unless reset.
5. **Enforce in the database**, not only in the ORM:
   - Silo: separate database or credentials per tenant; route connections by tenant; never reuse a connection across tenants.
   - Pool: `tenant_id` on every tenant-owned table, part of every unique constraint and leading every hot index; RLS as the backstop. Follow [references/postgres-rls-pitfalls.md](references/postgres-rls-pitfalls.md) exactly.
   - Set the context per transaction: `SELECT set_config('app.tenant_id', $1, true)` (equivalent to `SET LOCAL`) as the first statement inside the transaction. Session-level `SET` leaks to the next client under transaction pooling.
6. **Scope every secondary store** (see table in Decision criteria): key prefixes, per-tenant indices or mandatory filters, per-tenant storage prefixes with policies that bind the prefix, and tenant id in every message.
7. **Add fairness controls** for noisy neighbours: per-tenant rate limits and quotas at the edge, per-tenant concurrency caps on workers, fair or per-tenant queues, `statement_timeout` for the application role, and a path to move a heavy tenant to its own shard or silo.
8. **Write cross-tenant leak tests** from [references/leak-test-matrix.md](references/leak-test-matrix.md): two tenants, every endpoint and job, attempts to read, list, update and delete the other tenant's objects.
9. **Verify** as below and produce the output.

## Decision criteria

| Model | Isolation strength | Cost / ops | Main risk | Choose when |
|---|---|---|---|---|
| Silo (database or cluster per tenant) | Strongest; blast radius of one tenant | Highest; N migrations, N connection pools | Migration drift across tenants; connection exhaustion | Regulated data, contractual isolation, very large tenants, per-tenant restore or residency |
| Bridge (schema per tenant in a shared cluster) | Medium; relies on `search_path` and grants | Medium; catalog bloat at high tenant counts | `search_path` leaking across pooled connections | Moderate tenant counts needing per-tenant schema changes or restore |
| Pool (shared tables + `tenant_id` + RLS) | Depends entirely on correct enforcement | Lowest | One missing predicate or bypassing role exposes everyone | Many small tenants, uniform schema |
| Hybrid (pool by default, silo tier) | Per tier | Medium | Two code paths to test | Mixed customer sizes; enterprise tier upsell |

Secondary store scoping:

| Store | Pooled approach | Failure mode to test |
|---|---|---|
| Cache (Redis, Memcached, in-process) | Key = `t:{tenant_id}:...`, built by one helper; never cache a response computed with tenant context under a tenant-less key | Shared memoised function keyed only on arguments |
| HTTP/CDN cache | `Cache-Control: private` or vary on the tenant-determining input; never cache authenticated responses publicly | Tenant A's page served to tenant B from the edge |
| Queue / stream | `tenant_id` in envelope; consumer sets and clears context per message; per-tenant or fair queues for heavy tenants | Worker reuses context from the previous message |
| Search (Elasticsearch/OpenSearch) | Per-tenant index for large tenants; otherwise every query passes through one function that adds a `tenant_id` filter, or a filtered alias per tenant | Query built without the filter; aggregations across tenants |
| Object storage | Prefix `tenants/{tenant_id}/`; access through short-lived presigned URLs generated after an ownership check; bucket policy or IAM conditions bound to prefix where supported | Object key accepted from client without prefix check; path traversal in key |
| Vector store / embeddings | Namespace or collection per tenant, or mandatory metadata filter | Retrieval returns another tenant's chunks |
| Encryption keys | Per-tenant data keys under a KMS key; enables crypto-shredding on offboarding | Single key makes per-tenant erasure impossible |
| Logs / analytics | Tenant id as a field for filtering; restrict who can query cross-tenant | Support tool exporting all tenants' logs |

Trade-off to state explicitly: RLS is a backstop that catches the missing predicate, not a replacement for application-level scoping; application-level scoping alone fails silently on the first forgotten query.

## Safety requirements

- Never run queries that read real tenant data, or test leak scenarios, against production or shared environments without explicit human approval of the exact commands and target.
- Granting `BYPASSRLS`, superuser, table ownership to the application role, or adding a cross-tenant "admin" code path is a security-boundary change: require human sign-off and an audit-logging design.
- If a real cross-tenant exposure is found, stop feature work, report it to the human with evidence and affected scope, and do not attempt silent cleanup; breach notification decisions belong to humans (see `gdpr-data-lifecycle`).
- Do not print connection strings, tenant API keys or customer data while inspecting the system; use counts and ids.

## Verification

Provide evidence, not assertions:

1. Role check: the application role is not superuser, has `rolbypassrls = false`, and owns no tenant tables (queries in Preconditions). If it must own them, `FORCE ROW LEVEL SECURITY` is set: `SELECT relname, relrowsecurity, relforcerowsecurity FROM pg_class WHERE relname = '<table>';`.
2. Coverage check: every table with a `tenant_id` column has RLS enabled and at least one policy (query in the RLS reference).
3. Fail-closed check: as the application role, with no tenant context set, `SELECT count(*)` on a tenant table returns 0 or errors; with tenant A set, rows of tenant B are invisible and `INSERT` of a tenant-B row is rejected by `WITH CHECK`.
4. Pool leak check: run a test that sets tenant A in one transaction, commits, and confirms the next transaction on the same pooled connection sees no tenant context.
5. Leak test suite from the matrix passes: cross-tenant reads return 404 (not 403, which confirms existence), lists never contain foreign ids, and background jobs refuse to run without a tenant.
6. Secondary stores: tests or code search showing every cache key, search query and storage key goes through the scoping helper (e.g. `rg -n "redis\.(get|set)\(" --glob '!**/tenant_cache*'` returns nothing).

If a check cannot be run here (no database, no pooler in the test environment), say which and why; do not claim it passed.

## Expected output

1. Isolation contract and chosen model per data class, with reasons.
2. Tenant identity source and propagation design across request, job and message paths.
3. Database enforcement: roles, ownership, RLS policies (SQL), context-setting code, index changes.
4. Secondary store scoping table filled for this system.
5. Noisy-neighbour controls with the limits chosen and how they are observed.
6. Leak tests added (file paths), verification evidence gathered, and checks still outstanding.
7. Items needing human approval.

## Failure conditions

Stop and ask instead of guessing when:

- The tenant id is client-supplied and the membership check cannot be located.
- The application connects as a superuser or table owner and changing roles needs operations access.
- The pooler mode is unknown and the design depends on session state.
- A cross-tenant feature (reseller, shared workspace, support impersonation) exists with no defined authorization rule.
- Evidence suggests an actual exposure has occurred.
