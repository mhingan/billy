# Reading execution plans

## PostgreSQL `EXPLAIN (ANALYZE, BUFFERS)`

Plans are trees; execution pulls rows from leaves upward. Each node shows:

| Field | Meaning | Watch for |
|---|---|---|
| `cost=a..b` | Planner estimate in arbitrary units: startup..total | Compare only between plans of the same query |
| `rows=` (estimate) | Rows per loop the planner expects | Compare to actual rows |
| `actual time=a..b` | Milliseconds per loop: first row..last row | Multiply by `loops` for total |
| `rows=` (actual) | Average rows returned per loop | Far from estimate -> misestimate |
| `loops=` | Times this node executed | Large on the inner side of nested loops |
| `Rows Removed by Filter` | Rows read then discarded (per loop) | High value on a scan -> missing or unusable index |
| `Buffers: shared hit/read/dirtied/written` | 8 kB pages from cache / from disk (OS cache may still serve "read") | High `read` dominates cold latency |
| `temp read/written` | Spill files | Sort/hash/materialise exceeding `work_mem` |
| `Heap Fetches` (index-only scan) | Rows that needed a heap visit | High -> vacuum / visibility map stale |
| `Sort Method` | `quicksort`, `top-N heapsort`, `external merge` | `external` means disk |
| `Batches` (Hash) | > 1 means the hash table spilled | Raise `work_mem` in session as an experiment, or reduce input |

Exclusive time of a node = its `actual total time x loops` minus the same for its children (approximate for parallel plans and CTEs). Rank nodes by exclusive time.

Join types:

- **Nested Loop**: cheap when the outer side is small and the inner side uses an index; bad when the outer side is underestimated.
- **Hash Join**: builds a hash table from the smaller input; good for large unsorted inputs; check `Batches`.
- **Merge Join**: needs both inputs sorted; good when indexes already provide order.
- **Memoize** (PostgreSQL 14+): caches inner results of a nested loop; check hit/miss counts.

Parallel plans: `Workers Planned/Launched`; actual rows on worker nodes are per process, so totals require multiplying by participating processes.

Generic vs custom plans: prepared statements may switch to a generic plan after several executions; if the application uses prepared statements, check with `EXPLAIN (ANALYZE) EXECUTE stmt(...)` or `plan_cache_mode` in a session.

Visualisers such as explain.depesz.com or explain.dalibo.com help reading; do not paste plans containing customer data into public tools.

## Common misestimate causes (PostgreSQL)

| Cause | Signal | Fix |
|---|---|---|
| Stale statistics after bulk load | `last_analyze` old; estimate near old row count | `ANALYZE t` |
| Correlated columns (`city`, `zip`) | Estimate = product of selectivities, far too low | `CREATE STATISTICS s (dependencies, mcv) ON city, zip FROM t; ANALYZE t;` |
| Skewed values beyond MCV list | Popular value estimated as rare | Raise `SET STATISTICS` on the column |
| Expression in predicate | Default selectivity guesses | Expression index (gets its own statistics) |
| Type mismatch / cast | Index not used, filter on cast | Match parameter types to column types |
| CTE / function boundaries | Fixed row estimates (e.g. functions default to 1000 rows) | Inline the query; set `ROWS` on the function |
| Join on multiple columns | Underestimated join size | Extended statistics; rewrite |

## MySQL `EXPLAIN`

Tabular columns:

| Column | Watch for |
|---|---|
| `type` | Access type, best to worst roughly: `const`, `eq_ref`, `ref`, `range`, `index` (full index scan), `ALL` (full table scan) |
| `possible_keys` / `key` | Index considered vs chosen; `NULL` key with `ALL` -> scan |
| `key_len` | How many bytes of a composite index are used -> how many leading columns |
| `rows` | Estimated rows examined |
| `filtered` | Estimated percentage remaining after the condition |
| `Extra` | `Using index` (covering), `Using where`, `Using filesort`, `Using temporary`, `Using index condition` (ICP) |

`EXPLAIN ANALYZE` (MySQL 8.0.18+) prints an iterator tree with actual time, rows and loops, similar to PostgreSQL; it executes the query. `EXPLAIN FORMAT=JSON` adds cost details. InnoDB secondary indexes implicitly contain the primary key columns, which affects covering-index design.

## Primary sources

- PostgreSQL documentation, "Using EXPLAIN": https://www.postgresql.org/docs/current/using-explain.html
- PostgreSQL documentation, "Statistics Used by the Planner": https://www.postgresql.org/docs/current/planner-stats.html
- MySQL Reference Manual, "EXPLAIN Output Format": https://dev.mysql.com/doc/refman/8.0/en/explain-output.html
