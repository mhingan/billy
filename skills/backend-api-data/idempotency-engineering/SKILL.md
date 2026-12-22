---
name: idempotency-engineering
description: Make retried, replayed and duplicated requests and messages safe - idempotency keys with fingerprints and TTLs, dedup tables, unique constraints, outbox and inbox, concurrent duplicate handling. Use when a write can be retried or a consumer is at-least-once.
license: MIT
metadata:
  title: Idempotency Engineering
  version: "0.1.0"
  status: experimental
  tags: idempotency, deduplication, outbox, messaging, reliability, consistency
  tested-with: claude-code
---

# Idempotency Engineering

## Purpose

Networks lose responses, clients retry, load balancers replay, brokers redeliver and operators re-run jobs. Any write path that is not idempotent will eventually double-charge, double-ship or double-email. "Exactly-once" delivery does not exist across a network boundary; what systems achieve is at-least-once delivery plus idempotent processing, giving exactly-once *effects*. This Skill designs that processing: what identifies a logical operation, where the deduplication record lives, how it is made atomic with the side effect, what happens when two duplicates arrive concurrently, and how replay is tested.

## When to use

- A client, gateway, SDK or job runner retries a non-idempotent write (create order, charge payment, send notification, transfer funds).
- Designing or reviewing a message/event consumer on a broker with at-least-once delivery (Kafka, SQS, RabbitMQ, Pub/Sub, NATS JetStream).
- Implementing an `Idempotency-Key` header, a dedup table, or the transactional outbox/inbox pattern.
- An incident involving duplicate records, double side effects, or lost events after a crash between "commit" and "publish".

Do not use for: retry policy, backoff and timeouts (use `distributed-systems-resilience`); webhook delivery and signature design end to end (`webhook-reliability`); transaction isolation and locking in general (`transaction-integrity`); job scheduling and queue topology (`distributed-job-processing`); event architecture choices (`event-driven-architecture`); declaring idempotency headers in an API contract (`api-contract-first-design`).

## Scope and boundaries

In scope: operation identity, key scope and lifetime, request fingerprinting, storage and atomicity of dedup records, response replay, concurrency control for in-flight duplicates, consumer deduplication, outbox/inbox, natural idempotency via constraints and conditional writes, third-party idempotency, replay and duplicate testing.
Out of scope: broker configuration tuning beyond its delivery guarantee, distributed transactions / two-phase commit design, business reconciliation processes (only the hooks for them).

## Preconditions

Inspect before proposing anything:

1. Every path by which the operation can execute more than once: client retries, SDK auto-retries, gateway/mesh retries, broker redelivery, consumer rebalances, cron overlap, manual re-runs, replays from a dead-letter queue.
2. The side effects of the operation: local DB writes, messages published, calls to external providers (payment, email, SMS), files written. Each needs its own idempotency story.
3. Datastore capabilities: transactions, unique constraints, conditional writes (`INSERT ... ON CONFLICT`, `INSERT IGNORE`/`ON DUPLICATE KEY`, DynamoDB condition expressions, Redis `SET NX`), and whether the dedup store can share a transaction with the business write.
4. Whether downstream providers accept idempotency keys (many payment APIs do) and their key retention period.
5. Broker semantics actually in use: delivery guarantee, ordering scope (partition/queue/group), visibility timeout or ack deadline, redelivery limits, and whether "exactly-once" features (e.g. Kafka transactions, SQS FIFO deduplication window) cover only broker-internal effects.

## Workflow

1. **Define the logical operation and its identity.** Prefer a client-generated key (UUID per logical attempt, reused across retries) for API calls, a producer-assigned message ID or business key for events, and a natural key where the domain has one (`(merchant_id, external_order_ref)`). Never derive identity from timestamps or delivery metadata that changes on redelivery.
2. **Choose the mechanism** from the decision table: natural idempotency (unique constraint, upsert, conditional update, state-machine transition), an idempotency-key store, or a consumer inbox table.
3. **Specify the key contract** (API case), see [references/key-store-patterns.md](references/key-store-patterns.md):
   - Scope: key unique per (tenant/account, endpoint or operation), so different customers cannot collide or probe each other's keys.
   - Fingerprint: hash of the canonicalised request (method, path, relevant body fields). Same key + different fingerprint = client bug -> reject (e.g. 409 or 422), never silently replay.
   - Retention (TTL): at least the longest client retry horizon, including offline mobile clients and batch re-runs; state it explicitly and document it.
   - Stored outcome: final status code and response body (or a reference to the created resource) so retries get the original result.
4. **Make the dedup record atomic with the effect.** Insert the key/inbox row and perform the business write in the same database transaction; a unique constraint on the key decides the winner. If the dedup store is separate (e.g. Redis), you have two-phase state: document the crash windows and why each is acceptable or reconciled.
5. **Handle concurrent duplicates.** States: `in_progress` -> `completed` (with response) or `failed_retryable`. The second arrival while `in_progress` gets a conflict/"retry later" response (e.g. 409 with `Retry-After`) or waits with a bound; it must never execute the effect. Recover stuck `in_progress` records with a lease/expiry and a defined recovery action.
6. **Decide what is cached on failure.** Validation errors and other deterministic 4xx outcomes can be stored and replayed; transient failures (5xx before any effect, timeouts to dependencies) should release the key so the retry can proceed. If a failure happened after an external side effect, record that and reconcile rather than releasing.
7. **External side effects**: pass a derived idempotency key to providers that support it (e.g. `<our-key>:charge`), record the provider's reference, and for providers without idempotency, query-before-retry or reconcile. Unknown outcome after a timeout is a first-class state.
8. **Publishing events reliably (outbox)**: write the business change and an outbox row in one transaction; a relay publishes outbox rows and marks them sent. The relay is at-least-once, so every consumer must still deduplicate by event ID.
9. **Consuming at-least-once (inbox)**: in one transaction, insert `(consumer_name, message_id)` into an inbox/processed table with a unique constraint and apply the effect; on conflict, skip and ack. Ack the broker only after commit. For effects outside the database, combine the inbox with the external key from step 7.
10. **Ordering and versions**: dedup does not fix reordering. Where order matters, apply events conditionally on a version/sequence (`UPDATE ... WHERE version = :expected`) or ignore stale events by comparing a monotonic field.
11. **Retention and cleanup**: expire keys and inbox rows after the documented window in bounded batches; ensure the window exceeds broker retention and maximum redelivery/replay horizon, or accept and document that replays older than the window are not deduplicated.
12. **Test duplicates and replays** (Verification), then write up.

## Decision criteria

| Situation | Prefer | Avoid |
|---|---|---|
| Create with a natural business key | Unique constraint + `INSERT ... ON CONFLICT DO NOTHING` / return existing | App-level "check then insert" (races) |
| Create without natural key, public API | `Idempotency-Key` header, store in same DB/transaction as resource | Deduplicating on body hash alone (legit identical requests collide) |
| State change | Conditional transition (`UPDATE ... WHERE status = 'pending'`), check affected rows | Unconditional overwrite |
| Increment / balance change | Ledger entry with unique operation ID; derive balance | `balance = balance + x` on retry |
| Consumer writing to its own DB | Inbox table in the same transaction | Ack before processing; Redis-only dedup with no atomicity |
| Consumer calling an external API | Inbox + provider idempotency key; unknown-outcome reconciliation | Assuming broker "exactly-once" covers it |
| Publishing after DB commit | Transactional outbox | Dual write (commit then publish; crash loses event) |
| Dedup store separate from business DB | Acceptable for low-stakes effects with documented windows | For money movement without reconciliation |
| Broker-level dedup (SQS FIFO window, Kafka idempotent producer) | Treat as an optimisation | Treating as end-to-end exactly-once |

Trade-off to state explicitly: stronger guarantees cost an extra write per operation, storage for the retention window, and coupling of dedup state to the business datastore; the cost must be weighed against the consequence of a duplicate effect.

## Safety requirements

- Treat operations that move money, send external messages or change entitlements as high-stakes: require atomic dedup or a documented reconciliation path, and human review of the design.
- Do not "fix" duplicates already present in production data (deleting or merging rows, refunding) without explicit human approval, a backup reference and a reviewed query; produce the detection query and plan first.
- Adding unique constraints to existing tables can fail on existing duplicates and lock the table; plan the rollout with `database-schema-evolution`.
- Scope keys per tenant/caller so keys cannot be used to read another caller's stored response; stored responses may contain personal data - apply the same access control and retention rules as the resource.
- Do not replay or re-drive dead-letter or production messages to test deduplication without approval.

## Verification

1. **Sequential duplicate test**: send the same request/message twice with the same key; assert one effect (row count, ledger entries, provider calls on a fake) and identical responses.
2. **Concurrent duplicate test**: fire N identical requests in parallel (threads or async tasks against a real database, not mocks); assert exactly one effect and that the others receive the replayed response or a conflict.
   Sketch (pytest-style, real database; adapt to the project's test harness):
   ```python
   def test_concurrent_duplicates_create_one_payment(client, db):
       body = {"amount": 1000, "currency": "EUR"}
       headers = {"Idempotency-Key": "k-123"}
       with ThreadPoolExecutor(max_workers=10) as pool:
           results = list(pool.map(lambda _: client.post("/payments", json=body, headers=headers), range(10)))
       assert db.scalar("SELECT count(*) FROM payments") == 1
       assert fake_psp.charge_calls == 1
       ok = [r for r in results if r.status_code == 201]
       assert all(r.json() == ok[0].json() for r in ok)
       assert all(r.status_code in (201, 409) for r in results)
   ```
3. **Key misuse test**: same key, different payload -> rejected with the documented status; no effect.
4. **Crash-window tests**: inject a failure after the business commit but before the response/ack (kill the handler, raise after commit); retry and assert no second effect. For the outbox, kill the relay after publish but before marking sent; assert consumers deduplicate.
5. **Redelivery test** for consumers: deliver the same message ID twice and out of order; assert single effect and correct final state.
6. **Expiry test**: advance the clock past TTL and confirm documented behaviour.
7. **Production signal**: a query or metric that detects duplicates (e.g. `GROUP BY business_key HAVING count(*) > 1`) and a counter of dedup hits.

If tests cannot run against a real datastore here, say so; mocked storage cannot prove race safety.

## Expected output

1. Inventory of duplicate sources and side effects for the operation.
2. Operation identity and mechanism per side effect, with the decision rationale.
3. Key contract: scope, fingerprint fields, TTL, stored outcome, responses for in-progress and mismatched keys.
4. Schema and transaction boundaries (dedup/inbox/outbox tables, constraints), with crash-window analysis.
5. Test plan and test code for sequential, concurrent, misuse, crash and redelivery cases; evidence gathered.
6. Cleanup/retention job, monitoring, and items needing human approval.

## Failure conditions

Stop and ask instead of guessing when:

- The operation has an external side effect whose provider offers neither idempotency keys nor a status query, and the business impact of a duplicate is unknown.
- The dedup store cannot share a transaction with the effect and the acceptable duplicate/loss window has not been agreed.
- The retry/replay horizon (client behaviour, broker retention, DLQ re-drive practice) is unknown and determines the TTL.
- Existing production data already contains duplicates and someone asks to add a constraint or clean up.
- Requirements claim "exactly-once" end to end; clarify which effects must be exactly-once and restate as at-least-once plus idempotent processing.
