# Key store, inbox and outbox patterns

SQL below is PostgreSQL; adapt conflict syntax for other engines (`INSERT IGNORE` / `ON DUPLICATE KEY UPDATE` in MySQL, condition expressions in DynamoDB).

## Idempotency-key table (API)

```sql
CREATE TABLE idempotency_keys (
  scope           text        NOT NULL,   -- e.g. tenant id + operation name
  key             text        NOT NULL,   -- client-supplied
  fingerprint     bytea       NOT NULL,   -- sha256 of canonical request
  status          text        NOT NULL,   -- in_progress | completed
  locked_until    timestamptz,            -- lease for in_progress recovery
  response_status int,
  response_body   jsonb,
  resource_id     text,
  created_at      timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (scope, key)
);
CREATE INDEX ON idempotency_keys (created_at);  -- for TTL cleanup
```

Request flow (single database transaction per phase):

1. `INSERT ... (scope, key, fingerprint, status='in_progress', locked_until=now()+lease) ON CONFLICT DO NOTHING RETURNING key`.
2. Row inserted -> this request owns the key; perform the business write **in the same transaction** if possible, store the response, set `status='completed'`, commit.
3. No row inserted -> `SELECT ... FOR UPDATE` (or plain select) the existing row:
   - fingerprint differs -> reject (409/422, documented);
   - `completed` -> return stored response;
   - `in_progress` and lease valid -> 409 with `Retry-After` (or bounded wait);
   - `in_progress` and lease expired -> recovery path: determine whether the effect happened (look up `resource_id` or business key) before re-executing.

When the business write and key cannot share one transaction (effect is an external call), commit the `in_progress` row first, perform the call with a derived provider key, then record the outcome. The crash window between call and record is covered by the provider key and the recovery path.

## Fingerprint canonicalisation

- Include: method, route template, path parameters, body fields that affect the outcome.
- Exclude: headers that vary per retry (timestamps, tracing IDs, auth token refreshes).
- Canonicalise JSON (sorted keys, normalised numbers) before hashing so semantically identical retries match.

## TTL guidance

The retention window must cover the longest realistic gap between first attempt and last retry: client retry policy, offline/mobile queues, batch job re-runs, manual support re-submission. Many public APIs document a window of about a day; that is a product decision, not a law. After expiry, a retried key executes as new - document it.

## Inbox (consumer dedup)

```sql
CREATE TABLE inbox (
  consumer    text        NOT NULL,
  message_id  text        NOT NULL,
  received_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (consumer, message_id)
);
```

```
BEGIN;
INSERT INTO inbox (consumer, message_id) VALUES ($1, $2) ON CONFLICT DO NOTHING;
-- 0 rows inserted: duplicate -> COMMIT and ack, do nothing else
-- 1 row inserted: apply business effect here
COMMIT;
ack message   -- only after commit
```

If the process crashes after commit and before ack, the broker redelivers; the inbox row makes the redelivery a no-op.

## Transactional outbox

```sql
CREATE TABLE outbox (
  id           uuid        PRIMARY KEY,   -- becomes the event/message ID
  aggregate_id text        NOT NULL,
  type         text        NOT NULL,
  payload      jsonb       NOT NULL,
  created_at   timestamptz NOT NULL DEFAULT now(),
  published_at timestamptz
);
CREATE INDEX ON outbox (created_at) WHERE published_at IS NULL;
```

- Business write and outbox insert share one transaction.
- Relay: poll unpublished rows in order (`FOR UPDATE SKIP LOCKED` to run several relays), publish, set `published_at`. Or use log-based CDC on the outbox table.
- The relay can publish and crash before marking: duplicates are expected downstream; consumers use the outbox `id` as message ID.
- Per-aggregate ordering requires publishing to a partition keyed by `aggregate_id` and a single relay ordering per key.

## Natural idempotency patterns

| Operation | Pattern |
|---|---|
| Create with business key | `UNIQUE (tenant_id, external_ref)`; `INSERT ... ON CONFLICT (tenant_id, external_ref) DO NOTHING RETURNING id`, then select existing on conflict |
| State transition | `UPDATE orders SET status='shipped' WHERE id=$1 AND status='paid'`; 0 rows -> already done or invalid, distinguish by reading state |
| Set absolute value | `PUT` semantics: write full desired state; naturally idempotent |
| Monetary movement | Ledger rows with `UNIQUE (operation_id)`; balances derived or updated in the same transaction as the ledger insert |
| Apply versioned event | `UPDATE ... SET ..., version=$v WHERE id=$1 AND version < $v` |

## Exactly-once claims to challenge

- Broker "exactly-once" (e.g. Kafka idempotent producer and transactions) applies to writes within that broker's read-process-write loop; effects on external databases or APIs still need idempotent handling.
- FIFO queue deduplication windows are bounded in time; duplicates outside the window are delivered.
- Client libraries that "retry safely" usually mean retries of idempotent HTTP methods only.
