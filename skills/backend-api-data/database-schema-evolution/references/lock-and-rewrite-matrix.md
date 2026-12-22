# Lock and rewrite matrix

Original summary for planning. Always confirm against the documentation for the exact engine version in use:
PostgreSQL `ALTER TABLE` docs (https://www.postgresql.org/docs/current/sql-altertable.html) and explicit locking (https://www.postgresql.org/docs/current/explicit-locking.html);
MySQL online DDL (https://dev.mysql.com/doc/refman/8.0/en/innodb-online-ddl-operations.html).

## PostgreSQL (11+ unless noted)

| Operation | Lock | Table rewrite | Full scan | Notes |
|---|---|---|---|---|
| `ADD COLUMN` nullable, no default | ACCESS EXCLUSIVE (brief) | No | No | Metadata only. |
| `ADD COLUMN ... DEFAULT <constant>` | ACCESS EXCLUSIVE (brief) | No (11+) | No | Volatile defaults such as `random()` or `clock_timestamp()` still rewrite. |
| `ALTER COLUMN SET NOT NULL` | ACCESS EXCLUSIVE | No | Yes | 12+: skips the scan if a validated `CHECK (col IS NOT NULL)` exists. |
| `ADD CONSTRAINT CHECK ... NOT VALID` | ACCESS EXCLUSIVE (brief) | No | No | Enforced for new writes only. |
| `VALIDATE CONSTRAINT` | SHARE UPDATE EXCLUSIVE | No | Yes | Does not block reads or writes. |
| `ADD FOREIGN KEY ... NOT VALID` | SHARE ROW EXCLUSIVE on both tables (brief) | No | No | Validate separately. |
| `CREATE INDEX` | SHARE | No | Yes | Blocks writes for the whole build. |
| `CREATE INDEX CONCURRENTLY` | SHARE UPDATE EXCLUSIVE | No | 2 scans | Cannot run inside a transaction block; a failure leaves an `INVALID` index to drop. |
| `ALTER COLUMN TYPE` | ACCESS EXCLUSIVE | Usually yes | Yes | Binary-coercible changes (e.g. `varchar(n)`->`text`, widening `varchar`) avoid the rewrite. |
| `RENAME COLUMN` / `RENAME TABLE` | ACCESS EXCLUSIVE (brief) | No | No | Fast but breaks every running reader of the old name. |
| `DROP COLUMN` | ACCESS EXCLUSIVE (brief) | No | No | Space is reclaimed only by a later rewrite; data is gone logically. |

### The lock queue hazard

Even a "brief" ACCESS EXCLUSIVE lock waits behind any long-running transaction on the table, and every later query queues behind the waiting DDL. One slow analytics query can turn a millisecond `ADD COLUMN` into an outage. Mitigation: `SET lock_timeout = '3s'` (or similar) and retry with backoff.

Inspect blockers before running DDL:

```sql
SELECT pid, state, xact_start, query
FROM pg_stat_activity
WHERE xact_start < now() - interval '1 minute'
ORDER BY xact_start;
```

## MySQL 8.0 InnoDB (summary)

| Operation | Typical algorithm | Concurrent DML |
|---|---|---|
| Add column (last position) | INSTANT (8.0.12+) | Yes |
| Add secondary index | INPLACE | Yes |
| Drop index | INPLACE | Yes |
| Change column type | COPY | No |
| Add foreign key (`foreign_key_checks=0`) | INPLACE | Yes |

Specify `ALGORITHM=... , LOCK=...` explicitly so MySQL fails instead of silently falling back to a blocking copy. Large changes are commonly done with online schema change tools (gh-ost, pt-online-schema-change); evaluate their trigger/binlog requirements first.
