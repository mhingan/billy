---
name: database-schema-evolution
description: Plan, sequence and verify relational schema changes that must ship without downtime or data loss - expand/contract migrations, deploy ordering against running code, lock and rewrite risk, backfills and rollback limits. Use when writing or reviewing a migration.
license: MIT
metadata:
  title: Database Schema Evolution
  version: "0.1.0"
  status: experimental
  tags: database, migrations, postgresql, mysql, zero-downtime, expand-contract
  tested-with: claude-code
---

# Database Schema Evolution

## Purpose

Schema changes fail in production for reasons that are invisible in a local database: a lock queue behind a long transaction, a table rewrite on 400 M rows, old application pods that still write the dropped column, or a rollback that cannot restore deleted data. This Skill turns a desired schema change into a sequence of individually safe, deployable steps with an explicit verification and rollback story for each.

## When to use

- Writing, reviewing or splitting a migration file (Alembic, Django, Rails, Flyway, Liquibase, Prisma, Knex, golang-migrate, raw SQL).
- Renaming/dropping columns or tables, changing types, adding `NOT NULL`, constraints, foreign keys or indexes on populated tables.
- Planning a backfill or data migration that runs alongside live traffic.

Do not use for: query tuning (use `sql-query-optimization`), designing a new schema with no existing data, or tenant isolation design (`multi-tenant-isolation`). Release orchestration of the whole deploy belongs to a release Skill; this Skill only defines the database-side ordering constraints.

## Scope and boundaries

In scope: migration decomposition, lock/rewrite risk per statement, ordering relative to application deploys, backfill design, rollback feasibility, verification queries.
Out of scope: choosing a database engine, ORM model design beyond what the migration needs, running migrations against shared or production databases.

## Preconditions

Inspect before proposing anything:

1. Engine and **exact major version** (`SELECT version();`). Lock behaviour differs materially between versions (e.g. PostgreSQL 11+ adds a column with a constant default without a rewrite; earlier versions rewrite).
2. Migration tool, how migrations are run (CI step, init container, manual) and whether each migration runs inside a transaction.
3. Approximate row counts and write rate of affected tables. If unknown, say so and treat the table as large.
4. Every reader and writer of the affected columns: application code, background jobs, reports, replicas, CDC/ETL consumers, other services. Search the codebase for the column and table names.
5. Deploy model: can old and new application versions run simultaneously (rolling deploy, blue/green, canary)? Assume yes unless proven otherwise.

## Workflow

1. **State the target** as a before/after schema diff and the invariant that must hold throughout ("every order row has a non-null customer reference at all times").
2. **Classify each statement** with [references/lock-and-rewrite-matrix.md](references/lock-and-rewrite-matrix.md): metadata-only, scan (validates under lock), or rewrite; and which lock level it takes.
3. **Decompose into expand -> migrate -> contract** ([references/expand-contract-patterns.md](references/expand-contract-patterns.md)):
   - *Expand*: additive, backward-compatible changes only (nullable column, new table, index built concurrently, constraint added `NOT VALID`).
   - *Migrate*: dual-write in application code, then backfill in bounded batches, then validate.
   - *Contract*: remove old column/constraint only after no deployed code version reads or writes it.
4. **Pin the deploy order** per step: "migration before app vN+1" or "app vN+1 before migration". Each step must be compatible with both the currently running and the next application version.
5. **Design the backfill**: batches by primary key range, bounded batch size, commit per batch, idempotent (`WHERE new_col IS NULL`), resumable, throttled, observable progress. Never one `UPDATE` over the whole table.
6. **Set safety rails** for every DDL statement: `lock_timeout` (e.g. `SET lock_timeout = '5s'`) and `statement_timeout`; retry policy on lock timeout; concurrent index builds outside a transaction block.
7. **Write the rollback plan per step** and mark irreversible steps explicitly (drops, lossy type narrowing, destructive backfills).
8. **Run the static check** (optional, deterministic, read-only): `python3 scripts/lint_migration.py path/to/migration.sql` flags common hazardous patterns in raw SQL. It is a heuristic aid, not proof of safety.
9. **Verify** as described below, then produce the output.

## Decision criteria

| Situation | Prefer | Avoid |
|---|---|---|
| Rename a column | Add new column, dual-write, backfill, switch reads, drop old | `RENAME COLUMN` while old code is live |
| Add `NOT NULL` to a large table (PostgreSQL 12+) | `CHECK (col IS NOT NULL) NOT VALID` -> `VALIDATE CONSTRAINT` -> `SET NOT NULL` (uses the validated check) -> drop check | Direct `SET NOT NULL` (full scan under `ACCESS EXCLUSIVE`) |
| Add foreign key | `ADD CONSTRAINT ... NOT VALID`, then `VALIDATE CONSTRAINT` | Validating FK in the same statement on a hot table |
| Add index | `CREATE INDEX CONCURRENTLY` (PostgreSQL), `ALGORITHM=INPLACE, LOCK=NONE` (MySQL) where supported | Plain `CREATE INDEX` on a written table |
| Change column type | New column + backfill + swap, unless the cast is binary-coercible (e.g. `varchar(n)` -> `text` in PostgreSQL) | `ALTER TYPE` requiring a rewrite on a large table |
| Small table (< ~100k rows), low traffic, maintenance window available | Simple single migration is acceptable; state the reason | Over-engineering a 3-phase rollout |

Trade-off to state explicitly: expand/contract costs extra releases and temporary code complexity in exchange for zero downtime and a real rollback path.

## Safety requirements

- Never run migrations, backfills or `VALIDATE` against shared, staging or production databases without explicit human approval of the exact commands and target.
- Treat `DROP`, `TRUNCATE`, `DELETE` without bounded `WHERE`, lossy type changes and destructive backfills as irreversible: require a verified backup or snapshot reference and a human sign-off.
- Do not print connection strings or credentials found in config while inspecting the environment.
- Do not "fix" a failed migration by editing an already-applied migration file; add a new migration.

## Verification

Provide evidence, not assertions:

1. Apply the full migration chain to a disposable database built from the current schema (`docker run postgres:<same-major>` or the project's test DB), then run the downgrade/rollback steps that are declared reversible.
2. Run the application test suite against both the *pre-* and *post-*expand schema to show backward compatibility.
3. For each risky statement, show the lock it takes. PostgreSQL: run the DDL in a transaction in one session and query `pg_locks` joined to `pg_class` from another before committing.
4. Backfill: run on a dataset with representative row counts (or a scaled sample), report rows/second and confirm idempotency by running it twice.
5. Validation queries proving the invariant, e.g. `SELECT count(*) FROM orders WHERE customer_id IS NULL;` returns 0 before contract.

If any of these cannot be executed in the current environment, say which and why; do not claim they passed.

## Expected output

A migration plan containing:

1. Target diff and invariant.
2. Ordered steps; each with SQL/migration code, lock level, rewrite (yes/no), deploy ordering, estimated duration basis, rollback, reversible (yes/no).
3. Backfill design (batch size, ordering key, throttling, resume strategy).
4. Application code changes required per phase (dual-write, read switch, removal).
5. Verification evidence actually gathered, and checks still outstanding.
6. Explicit list of steps needing human approval.

## Failure conditions

Stop and ask instead of guessing when:

- The engine version, table size or deploy model cannot be determined and the answer changes the plan.
- A column is read or written by code outside the repository (other services, analytics) and the owners are unknown.
- The requested change is inherently lossy and no backup/retention decision has been made.
- The migration tool's transaction behaviour conflicts with a required non-transactional statement (e.g. `CREATE INDEX CONCURRENTLY` inside a wrapped transaction) and the tool configuration is unclear.
