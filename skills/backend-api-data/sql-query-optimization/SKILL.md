---
name: sql-query-optimization
description: Diagnose and fix slow SQL from evidence - read PostgreSQL and MySQL execution plans, design composite, covering and partial indexes, fix N+1 patterns, stale statistics, cardinality misestimates and offset pagination. Use when a query or endpoint is slow.
license: MIT
metadata:
  title: SQL Query Optimization
  version: "0.1.0"
  status: experimental
  tags: sql, postgresql, mysql, query-plans, indexing, performance
  tested-with: claude-code
---

# SQL Query Optimization

## Purpose

Slow queries are usually fixed by guessing - adding an index on whatever column appears in `WHERE`, rewriting the query until it "feels" faster, or raising memory settings. Guesses add write overhead, bloat and new regressions. This Skill works from evidence: capture the real plan with real parameters, find the node where time and rows actually go, explain why the planner chose it, apply the smallest change (query shape, index, statistics, or application access pattern) and prove the improvement with a before/after plan.

## When to use

- A specific query, ORM call or endpoint is slow, times out, or shows up in `pg_stat_statements`, the MySQL slow query log or APM traces.
- Reviewing a new query or index in a pull request.
- Many similar queries per request (N+1) or pagination that slows as page number grows.
- A plan changed after data growth, an upgrade, or a statistics refresh.

Do not use for: shipping the index or schema change safely to a live database - `CREATE INDEX CONCURRENTLY`, lock timeouts, expand/contract (use `database-schema-evolution`); lock contention and engine internals in depth (`postgresql-locking-and-indexing`); ORM-specific migration mechanics (`django-orm-and-migrations`); caching as a substitute for a fix (`caching-strategy-design`); capacity and hardware sizing (`capacity-planning`).

## Scope and boundaries

In scope: plan capture and reading, index design, query rewrites, N+1 and batching, statistics and estimate fixes, keyset pagination, session-level setting experiments, verification on representative data.
Out of scope: server-wide configuration tuning beyond identifying it as a cause, replication topology, sharding, changing isolation levels.

## Preconditions

Inspect before proposing anything:

1. Engine and **major version** (`SELECT version();`). Planner features differ by version (e.g. incremental sort, memoize, `INCLUDE` indexes, MySQL `EXPLAIN ANALYZE` and hash joins arrived in specific releases); qualify any version-dependent advice.
2. The exact SQL as executed, with representative parameter values. For ORMs, capture it from query logs or the ORM's SQL output rather than reconstructing it. Prepared statements may use a generic plan that differs from a plan with literal values.
3. Table sizes and data distribution for involved columns: `pg_class.reltuples`, `pg_stats` (`n_distinct`, `most_common_vals`, `correlation`); MySQL `information_schema.TABLES`, `SHOW INDEX` cardinality. Skewed values change the right answer.
4. Existing indexes on involved tables (`\d table`, `pg_indexes`, `SHOW INDEX FROM t`), and their usage (`pg_stat_user_indexes.idx_scan`). Do not add an index that duplicates a prefix of an existing one.
5. Write rate of the table: each index costs write amplification and, in PostgreSQL, may prevent HOT updates.
6. Where you are allowed to run `EXPLAIN ANALYZE`: a local or staging copy with production-like volume is the default.

## Workflow

1. **Reproduce and measure** the query in isolation with representative parameters. Record latency and frequency (total time = mean x calls is what matters; `pg_stat_statements` gives both).
2. **Capture the plan.**
   - PostgreSQL: `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) <query>;` for analysis; text format for reading. `ANALYZE` **executes the statement**.
   - MySQL 8.0.18+: `EXPLAIN ANALYZE <query>` (also executes); otherwise `EXPLAIN FORMAT=JSON` or tabular `EXPLAIN` for estimates.
   - For a data-modifying statement, analyse it only inside `BEGIN; EXPLAIN ANALYZE ...; ROLLBACK;` on a non-production copy, or use plain `EXPLAIN` without `ANALYZE`.
3. **Summarise hotspots** (PostgreSQL JSON): `python3 scripts/explain_summary.py plan.json` flags large sequential scans, row misestimates (actual vs planned, default 10x), sorts and hashes spilling to disk, and nested loops whose inner side runs many times. It is read-only and parses a saved file. Then read the full plan using [references/plan-reading.md](references/plan-reading.md).
4. **Locate the dominant node**: the node with the largest exclusive time (its actual total time x loops minus its children), or the highest buffer reads. Fix that node first; ignore cost numbers when actual timings are available. Example excerpt (text format) and how to read it:
   ```
   Nested Loop  (cost=0.43..9182.11 rows=50 width=64) (actual time=0.05..1210.4 rows=48210 loops=1)
     ->  Seq Scan on orders o  (rows=50) (actual time=0.02..410.7 rows=48210 loops=1)
           Filter: (status = 'open'::text)
           Rows Removed by Filter: 951790
           Buffers: shared hit=120 read=9000
     ->  Index Scan using customers_pkey on customers c  (rows=1) (actual time=0.01..0.01 rows=1 loops=48210)
   ```
   The scan reads about a million rows to return 48k (missing or unusable index on `status`), the planner expected 50 rows (roughly 1000x underestimate, so the nested loop was chosen), and the inner index scan runs 48,210 times. Fix the estimate and access path on `orders` first; the join choice usually follows.
5. **Explain the cause** before changing anything. Typical causes:
   - Misestimate (actual rows far from planned) -> wrong join order or join type downstream. Check statistics age (`pg_stat_user_tables.last_analyze`/`last_autoanalyze`), correlated predicates, functions on columns, type mismatches, parameter-sensitive plans.
   - Missing or unusable index -> seq scan with high `Rows Removed by Filter`; implicit casts, leading wildcard `LIKE '%x'`, non-sargable expressions, wrong column order.
   - Sort or hash spilling to disk -> `Sort Method: external merge`, `Batches > 1`; an index providing the order, a smaller result set, or session `work_mem` as an experiment.
   - Many loops -> nested loop over a large outer side, or N+1 from the application.
   - High heap fetches on index-only scans -> visibility map stale (vacuum).
6. **Choose the fix** from the decision table: query rewrite, index (see [references/index-design.md](references/index-design.md)), statistics, or application change. Prefer the change with the smallest write-side cost.
7. **Fix statistics problems at the source**: `ANALYZE table;` (PostgreSQL; read-only for data but takes a lightweight lock and resamples), raise per-column statistics target (`ALTER TABLE ... ALTER COLUMN ... SET STATISTICS n`), extended statistics for correlated columns (`CREATE STATISTICS ... (dependencies, ndistinct, mcv)`), MySQL `ANALYZE TABLE` or histograms (8.0+). Avoid planner hints or `enable_*` toggles in application code except as a diagnostic.
8. **Fix N+1** by batching (`WHERE id = ANY($1)` / `IN (...)`), joins, or ORM eager loading (`select_related`/`prefetch_related`, `includes`, `JOIN FETCH`, DataLoader). Verify by counting queries per request in a test.
9. **Replace deep OFFSET pagination with keyset**: `WHERE (created_at, id) < ($1, $2) ORDER BY created_at DESC, id DESC LIMIT n` with a matching composite index. Offset reads and discards all skipped rows.
10. **Re-capture the plan** on the same data and parameters and compare. Check other queries on the same table for regressions (a new index can change other plans).
11. **Hand off deployment** of any index or schema change to `database-schema-evolution` for safe rollout.

## Decision criteria

| Symptom in plan | Prefer | Avoid |
|---|---|---|
| Seq scan, selective filter, large table | B-tree on filter columns: equality columns first, then range/sort column | Separate single-column indexes hoping for bitmap AND |
| Filter on a small, stable subset (`status = 'open'`, `deleted_at IS NULL`) | Partial index `WHERE status = 'open'` | Full index over mostly irrelevant rows |
| Query reads few columns, hot path | Covering index (`INCLUDE (...)` in PostgreSQL 11+, or trailing key columns in MySQL InnoDB) for index-only scans | Wide covering indexes on write-heavy tables |
| `ORDER BY ... LIMIT` sorting many rows | Index matching filter equality columns then sort columns and direction | Raising `work_mem` globally |
| Function on column (`lower(email)`) | Expression index, or store normalised value | Leaving non-sargable predicate |
| Actual rows >> planned rows on correlated columns | Extended statistics / histograms, then re-plan | Forcing join order with hints |
| Planned rows wrong after bulk load | `ANALYZE` the table; review autovacuum/analyze thresholds | Waiting for autoanalyze on a critical path |
| Many identical queries differing by id | Batch / eager load | Adding an index (each query is already fast) |
| Deep `OFFSET` | Keyset pagination | Bigger instance |
| Low-selectivity predicate (most rows match) | Accept seq scan; reduce columns or pre-aggregate | Index the planner will (correctly) ignore |

Trade-off to state explicitly: every index speeds some reads and slows every write to that table, consumes storage and cache, and must be maintained. Remove indexes the change makes redundant.

## Safety requirements

- **`EXPLAIN ANALYZE` executes the statement.** Never run it on `INSERT`, `UPDATE`, `DELETE`, `MERGE` or DDL against production. On a non-production copy, wrap data-modifying statements in `BEGIN; ... ROLLBACK;` and be aware that side effects outside the transaction (sequences, triggers calling external systems) are not rolled back.
- Even read-only `EXPLAIN ANALYZE` of an expensive query against production consumes real resources; get approval and use `statement_timeout`.
- Creating or dropping indexes, `ANALYZE`, `VACUUM`, changing statistics targets or server settings on shared, staging or production databases require explicit human approval of the exact statement and target.
- Query plans and `pg_stats.most_common_vals` can contain real customer data; do not paste them into external tools or tickets without redaction.
- Do not print connection strings or credentials encountered while inspecting configuration.

## Verification

1. Before/after plans for the same query, parameters and dataset, with execution time and buffers (`shared hit/read`). Report the dominant node's change, not only the total.
2. Run the query several times and report a warm-cache figure and, if possible, a cold-cache one; one run is not a measurement.
3. Confirm the intended index is used (`Index Scan`/`Index Only Scan using <name>`) and estimates are now within a reasonable factor of actuals.
4. For N+1 fixes: a test asserting query count per request (e.g. Django `assertNumQueries`, a SQL log counter) before and after.
5. Write-side check: benchmark or reason about insert/update cost on the table; check `pg_stat_user_indexes` later for unused indexes.
6. Regression check: re-plan the other top queries on the touched tables.

If production-like data is unavailable, say the results are indicative only: planner choices depend on table size and statistics, so a plan on a small dev database may not match production.

## Expected output

1. Problem statement: query, parameters, frequency, current latency, plan excerpt for the dominant node.
2. Root cause with evidence from the plan (rows, loops, buffers, estimates).
3. Proposed change (rewrite, index DDL, statistics, application change) and alternatives rejected.
4. Write-side and storage cost of the change; indexes that become redundant.
5. Before/after evidence, or the exact commands to gather it.
6. Rollout note for any DDL (hand-off to `database-schema-evolution`) and items requiring human approval.

## Failure conditions

Stop and ask instead of guessing when:

- The only available environment for `EXPLAIN ANALYZE` is production, or the statement modifies data.
- The real SQL and parameters cannot be captured and the ORM-generated query is ambiguous.
- Data volume or distribution in available environments is far from production and the decision depends on it.
- The fix requires server-wide setting changes, or dropping an index whose other consumers are unknown.
- The query is slow because of lock waits rather than execution (plan is fast, wall time is not); hand over to `postgresql-locking-and-indexing`.
