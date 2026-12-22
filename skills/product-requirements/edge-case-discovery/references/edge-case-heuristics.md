# Edge-case heuristics catalogue

Sweep each category. For every heuristic, ask: does this feature have the ingredient? If yes, instantiate it with concrete values and find the code that handles it.

## 1. Boundaries and ranges

- Zero, one, many; minimum, maximum, min-1, max+1.
- Negative where only positive makes sense; non-integer where integer expected (1.5 items).
- Inclusive vs exclusive limits ("orders over 50" - is 50.00 included?).
- Integer overflow or database column limits (`int4`, `varchar(255)`, JSON number precision in JavaScript clients beyond 2^53).
- Pagination: page 0, last page, page beyond end, page size 0 or huge, items inserted or deleted between page requests.

## 2. Empty, null and missing

- Field absent vs present-and-null vs empty string vs whitespace-only.
- Empty list, empty file, empty search result, empty CSV with only a header.
- Optional relation missing (user with no team, order with no shipping address).
- Default values that silently hide missing data.

## 3. Text and unicode

- Leading/trailing whitespace, internal multiple spaces, tabs and newlines in single-line fields.
- Non-ASCII letters, right-to-left scripts, emoji (multi-code-unit), combining characters.
- Normalisation: visually identical strings that differ in bytes (NFC vs NFD) breaking uniqueness or search.
- Case folding for uniqueness (emails, usernames) and locale-specific casing rules (Turkish dotted/dotless i).
- Length measured in bytes vs code points vs grapheme clusters; truncation splitting a character.
- Characters with meaning downstream: quotes, `<`, `&`, `,` in CSV, `=` at the start of a spreadsheet cell, path separators in file names.

## 4. Time, dates and time zones

- Which zone defines "today", "end of month", "cut-off": user, account, server, or UTC.
- DST transitions: the skipped hour (local times that do not exist) and the repeated hour (ambiguous local times); daily jobs scheduled inside those hours; durations computed across the change.
- Month ends (31st), leap day, year boundaries, ISO week numbering vs calendar year.
- Clock skew between services; timestamps from clients; events arriving out of order or late.
- Storing local time without zone; zone database updates changing future rules.
- Recurring schedules ("every month on the 31st").

## 5. Money and numeric precision

- Binary floating point for currency amounts; use decimal or integer minor units.
- Currencies with 0 or 3 minor units; currency mismatch between operands.
- Rounding mode (half-up, half-even) and *where* rounding happens: per line vs per total, before vs after tax, so that parts sum to the whole.
- Splitting an amount (3 instalments of 100.00) and allocating the remainder cent.
- Partial refunds summing to more than the charge; refunds after a currency rate change.

## 6. Locale and formatting

- Decimal and thousands separators in input parsing ("1.234,56").
- Date formats (day/month order), first day of week, 12/24 hour clock.
- Sorting and collation; names without a "first/last" split; addresses without postcodes.
- Translations longer than the original; pluralisation rules beyond singular/plural.

## 7. Concurrency

- Two actors editing the same entity (lost update); last-write-wins vs optimistic locking.
- Double submission (double click, two tabs, mobile retry).
- Check-then-act races: uniqueness checked in code but not by a constraint; stock reserved twice.
- Ordering: event B processed before event A; consumer parallelism on a partitioned queue.
- Long-running operation while the underlying entity is deleted or changed.

## 8. Retries, timeouts and idempotency

- Client retries after a timeout when the server actually succeeded.
- At-least-once delivery from queues and webhooks; duplicate messages.
- Retry storms and missing backoff/jitter; retries of non-idempotent operations (charges, emails).
- Timeout shorter upstream than downstream, so work continues after the caller gave up.

## 9. Partial failure

- Step 2 of 3 fails: database committed but event not published, or email sent but record not saved.
- Batch where some items fail: all-or-nothing vs per-item results, and how failures are reported.
- Dependency returns success with malformed or partial data.
- Recovery after a crash mid-operation: is the job resumable, does it double-apply?

## 10. Permissions and identity

- Actor without permission; actor whose permission is revoked mid-session.
- Acting on another tenant's or user's resource by ID (object-level authorisation).
- Deleted, suspended or merged accounts still referenced by data.
- Shared resources with multiple owners; ownership transfer.
- Admin or support impersonation and what it may change.

## 11. Scale and limits

- Very large inputs: file size, number of rows, list length in a request, deep nesting.
- Fan-out: one action notifying thousands of recipients.
- Unbounded growth: tables, logs, caches without retention.
- Rate limits of third parties; quotas reached mid-batch.

## 12. Lifecycle and state

- Actions on entities in every state, not just the expected one (cancel an already-shipped order).
- Re-entering a terminal state; resurrecting deleted entities.
- Migration of existing data that predates new validation rules.
- Feature flag toggled during an in-flight operation.

## 13. Environment and configuration

- Missing or invalid configuration at startup vs at first use.
- Different behaviour between environments (case-sensitive file systems, database collation, default time zone of the host).
- Dependency version differences between local and CI.
