# Expand / contract patterns

Each phase is a separate deploy. Old (N) and new (N+1) application versions must both work after every step.

## Rename column `a` -> `b`

1. Expand: add nullable `b`. (migration first)
2. App N+1: write both `a` and `b`, read `a`.
3. Backfill `b` from `a` in batches where `b IS NULL`.
4. App N+2: read `b`, still write both. Verify `count(*) WHERE b IS DISTINCT FROM a` = 0.
5. App N+3: stop writing `a`.
6. Contract: drop `a` (after N+2 is no longer deployed anywhere, including workers and cron).

Alternative for read-heavy systems: a view or generated column can bridge the gap; document who owns removing it.

## Add NOT NULL column with no sensible default

1. Add nullable column.
2. App writes it on every insert/update path (verify by grepping all insert sites, including bulk loaders).
3. Backfill historical rows.
4. Add `CHECK (col IS NOT NULL) NOT VALID`, `VALIDATE CONSTRAINT`.
5. `SET NOT NULL`, drop the redundant check.

## Split a table

1. Create the new table; dual-write from application (or trigger, with explicit removal plan).
2. Backfill with idempotent upserts keyed on the source primary key.
3. Compare row counts and checksums per key range.
4. Switch reads behind a flag; keep dual-writes for one release.
5. Stop writing the old shape; archive, then drop.

## Backfill template (PostgreSQL)

```sql
-- run repeatedly until it updates 0 rows; bounded, idempotent, resumable
WITH batch AS (
  SELECT id, customer_id FROM orders
  WHERE id > :last_id AND customer_ref IS NULL
  ORDER BY id
  LIMIT 1000
)
UPDATE orders o
SET customer_ref = c.ref
FROM batch b JOIN customers c ON c.id = b.customer_id
WHERE o.id = b.id
RETURNING o.id;
```

Persist `last_id` between batches, sleep between batches when replication lag or p99 latency rises, and log progress.

## Rollback reality

| Step | Rollback |
|---|---|
| Add column / table / index | Drop it (safe once no code depends on it). |
| Dual-write code | Redeploy previous version. |
| Backfill into a new column | Usually no rollback needed; old column is untouched. |
| Drop column/table | Only from backup or retained copy. Treat as irreversible. |
| Lossy type change | Irreversible without a copy of original values. |
