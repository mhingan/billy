# Index design

## Composite column order (B-tree)

A B-tree index on `(a, b, c)` can serve predicates on a leading prefix: `a`, `a, b`, `a, b, c`. Order columns as:

1. Columns compared with equality (`=`, `IN` with few values).
2. At most one range column (`<`, `>`, `BETWEEN`, `LIKE 'x%'`) or the `ORDER BY` columns.
3. Optional extra columns only to make the index covering.

Within equality columns, order matters less for lookups than for reuse: put the column shared by the most queries first so one index serves several. A range predicate on an earlier column stops later columns from narrowing the scan (they can still be filtered within the index).

`ORDER BY created_at DESC, id DESC LIMIT 50` with `WHERE tenant_id = $1` is served without a sort by `(tenant_id, created_at DESC, id DESC)`; mixed directions require matching directions in the index definition (or exact reverse).

PostgreSQL 18 adds B-tree skip scan, which can use an index without an equality on the leading column in some cases; do not rely on it for older versions.

## Covering indexes

An index-only scan avoids the heap when every referenced column is in the index.

- PostgreSQL 11+: `CREATE INDEX ... ON orders (customer_id, created_at) INCLUDE (total, status);` - `INCLUDE` columns are not part of the key (no ordering, not usable for predicates), but make the index covering. Effectiveness depends on the visibility map; check `Heap Fetches`.
- MySQL InnoDB: no `INCLUDE`; add trailing key columns. The primary key is implicitly present in every secondary index.

## Partial indexes (PostgreSQL)

`CREATE INDEX ... ON orders (created_at) WHERE status = 'open';` indexes only matching rows. The query predicate must imply the index predicate (the planner proves this for simple cases; parameterised values like `status = $1` usually do not match). Good for soft deletes, queues, and skewed status columns. MySQL has no partial indexes; functional indexes (8.0.13+) or generated columns are the nearest alternatives.

## Expression indexes

`CREATE INDEX ON users (lower(email));` serves `WHERE lower(email) = $1`. The query must use the identical expression. PostgreSQL gathers statistics on expression indexes after `ANALYZE`, which can also fix estimates.

## Other access methods (PostgreSQL)

| Type | Use for |
|---|---|
| GIN | `jsonb` containment, arrays, full-text, trigram (`pg_trgm`) for `LIKE '%x%'` |
| GiST / SP-GiST | Geometric, range types, exclusion constraints, nearest-neighbour |
| BRIN | Very large append-only tables where column values correlate with physical order (timestamps) |
| Hash | Equality only; rarely better than B-tree |

## Costs and hygiene

- Each index adds write cost to every insert and to updates of indexed columns; in PostgreSQL, updating any indexed column prevents HOT updates.
- Find unused indexes: `pg_stat_user_indexes WHERE idx_scan = 0` (check across all replicas and a full business cycle before dropping; statistics reset on some events).
- Find redundant indexes: an index whose columns are a leading prefix of another with the same properties.
- Unique indexes enforce constraints; never drop them as "unused".
- Build on live tables with `CREATE INDEX CONCURRENTLY` (PostgreSQL) or online DDL (MySQL); rollout belongs to `database-schema-evolution`.

## Keyset pagination template

```sql
-- first page
SELECT id, created_at, total FROM orders
WHERE tenant_id = $1
ORDER BY created_at DESC, id DESC
LIMIT 50;

-- next page: pass the last row's (created_at, id)
SELECT id, created_at, total FROM orders
WHERE tenant_id = $1 AND (created_at, id) < ($2, $3)
ORDER BY created_at DESC, id DESC
LIMIT 50;

-- supporting index
CREATE INDEX CONCURRENTLY orders_tenant_created_id_idx
  ON orders (tenant_id, created_at DESC, id DESC);
```

Row-value comparison `(a, b) < (x, y)` is supported by PostgreSQL and MySQL; in MySQL verify with `EXPLAIN` that it is executed as a range scan, otherwise expand it to `a < x OR (a = x AND b < y)`.
