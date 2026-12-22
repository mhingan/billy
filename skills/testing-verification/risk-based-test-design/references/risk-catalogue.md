# Risk prompt catalogue

Use as a checklist of questions while listing risks. Each "yes" becomes a candidate failure statement; discard those that do not apply to the change.

## Data and state

- Can a write partially succeed (two tables, a table and a queue, a database and a cache)?
- Can the same operation be applied twice (retry, double click, redelivered message, replayed webhook)?
- Can two writers interleave (lost update, check-then-act, counter increments)?
- Are there nullable, empty, very large, Unicode, or historical values the new code has never seen?
- Does a migration or backfill run while old code is still live?

## Boundaries and arithmetic

- Off-by-one on ranges, pagination, limits, quotas.
- Currency rounding, mixed currencies, negative amounts, zero.
- Time zones, daylight-saving transitions, leap days, clock skew, "end of month".
- Integer overflow, float comparison, precision loss in serialization (JSON numbers, JavaScript `Number`).

## Security and privacy

- Can a caller act on a resource they do not own (IDOR, tenant crossover)?
- Is any new input reflected into SQL, shell, HTML, file paths, logs or templates?
- Does the change log, cache or export personal data or secrets?
- Does it widen a permission, token scope or network exposure?

## Integration

- Does a consumer depend on a field, status code, ordering or error shape that changed?
- What happens on timeout, 5xx, rate limiting, partial response, slow response from a dependency?
- Are message schemas versioned; can old and new producers and consumers coexist?

## Operations

- Does the change require new configuration, secrets or infrastructure that may be absent in some environment?
- Can it be rolled back; does rollback leave data written by the new version unreadable?
- Will anyone notice if it fails silently (missing metric, alert, or reconciliation)?

## Scoring guide

| Score | Likelihood evidence | Impact consequence |
|---|---|---|
| 1 | Unchanged code, simple logic, stable history, good existing tests | Cosmetic or internal, easy to notice and revert |
| 2 | Modified, moderate complexity, some past defects, partial tests | Feature broken for some users, recoverable, visible |
| 3 | New or heavily changed, concurrency/time/money, repeated past fixes, no tests | Data loss/corruption, security or privacy breach, money, legal; silent or irreversible |
