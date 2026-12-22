---
name: distributed-systems-resilience
description: Design and verify how a service behaves when its dependencies are slow, failing or overloaded - deadlines, jittered retries with budgets, circuit breakers, bulkheads, load shedding and failure-mode analysis. Use when hardening remote calls or reviewing resilience config.
license: MIT
metadata:
  title: Distributed Systems Resilience
  version: "0.1.0"
  status: experimental
  tags: resilience, retries, timeouts, circuit-breaker, load-shedding, reliability
  tested-with: claude-code
---

# Distributed Systems Resilience

## Purpose

Most cascading outages are not caused by a dependency failing; they are caused by how callers react to it: timeouts longer than the caller's own deadline, retries multiplying load at every layer, thread pools exhausted by one slow downstream, and queues that accept work nobody will wait for. This Skill produces an explicit failure-mode analysis for each remote dependency and a coherent set of timeouts, retry policies, isolation and shedding mechanisms, verified by injecting the failures they are meant to handle.

## When to use

- Adding or reviewing a call to another service, database, cache, queue or third-party API.
- Reviewing resilience configuration: client timeouts, retry policies, service-mesh retry/outlier settings, circuit breaker libraries, connection pool sizes.
- After an incident involving retry storms, thread/connection pool exhaustion, cascading latency or a dependency brown-out.
- Designing behaviour under overload: admission control, priority, graceful degradation.

Do not use for: making retried writes safe (deduplication, idempotency keys, outbox - use `idempotency-engineering`); defining SLOs and error budgets (`slo-sli-error-budget-design`); running chaos experiments as a programme (`chaos-and-fault-injection`); load and capacity testing (`load-stress-capacity-testing`, `capacity-planning`); live incident handling (`production-incident-triage`); cache design (`caching-strategy-design`).

## Scope and boundaries

In scope: per-dependency failure-mode analysis, deadline budgets and propagation, retry policy (which errors, how many, backoff, jitter, budgets), circuit breakers, bulkheads and pool sizing, load shedding and backpressure, fallbacks and degradation, hedging, verification through fault injection in non-production environments.
Out of scope: consensus and replication protocol design, network infrastructure, choosing a service mesh, organisational incident process.

## Preconditions

Inspect before proposing anything:

1. Call graph for the request path: which dependencies are called, sequentially or in parallel, and which are on the critical path. Look for HTTP/gRPC clients, DB drivers, SDK clients and their construction sites.
2. Every layer that can retry: application code, client library defaults (many SDKs retry by default), service mesh or gateway, message broker redelivery. Retries at several layers multiply.
3. Current timeouts at every layer: connect, read/request, total, pool acquisition, DB `statement_timeout`, load balancer idle and gateway timeouts. Note unset values; some clients default to no timeout.
4. The caller's own latency objective or upstream deadline, and the dependency's observed latency distribution (p50/p99/p99.9) if metrics exist. If not available, say so; do not invent numbers.
5. Whether each operation is idempotent. Retrying a non-idempotent write without a deduplication mechanism is a correctness bug, not a resilience feature.
6. Concurrency model and pools: thread pools, async event loop, connection pool sizes per dependency, queue bounds.

## Workflow

1. **Build the failure-mode table** for each dependency using [references/failure-scenarios.md](references/failure-scenarios.md): failure mode (down/refusing, slow, partial errors, overloaded/throttling, wrong data, network partition), detection signal, current behaviour, desired behaviour, mechanism, test.
2. **Set the deadline budget top-down.** Start from the end-user or upstream deadline, subtract own processing, and allocate per downstream call. Each attempt's timeout must be shorter than the remaining budget; total time across retries must fit inside the caller's deadline. Propagate the deadline (e.g. gRPC deadlines, a `deadline`/timeout header in HTTP) and have servers stop work when it has expired.
3. **Base timeouts on measured latency**, typically somewhat above the dependency's high percentile for that operation, never on a round default. Set connect timeouts separately and short. Set pool-acquire timeouts so waiting for a connection cannot consume the whole budget.
4. **Define the retry policy per operation**:
   - Retry only transient failures: connection errors before the request was sent, 503/429 (honour `Retry-After`), gRPC `UNAVAILABLE`, deadlocks/serialization failures in databases. Do not retry 4xx validation errors, authentication failures, or timeouts on non-idempotent writes.
   - Exponential backoff with jitter (e.g. "full jitter": sleep = random(0, min(cap, base * 2^attempt))). Small attempt count; cap total time by the deadline.
   - Retry budget: limit retries to a fraction of requests per client (token bucket), so retries cannot multiply load during an outage.
   - Retry at one layer only - usually the one closest to the failing call with knowledge of idempotency. Disable or align retries elsewhere.
   - Writes are retried only with an idempotency key or natural idempotency (hand off design to `idempotency-engineering`).
   Shape of a correct policy (language-neutral sketch, not a library API):
   ```python
   def call_with_retry(op, deadline, budget, max_attempts=3, base=0.05, cap=1.0):
       for attempt in range(max_attempts):
           remaining = deadline - now()
           if remaining <= 0:
               raise DeadlineExceeded()
           try:
               return op(timeout=min(per_attempt_timeout, remaining))
           except Exception as err:
               if not is_retryable(err) or attempt == max_attempts - 1 or not budget.try_spend():
                   raise
               sleep_for = retry_after(err) or random.uniform(0, min(cap, base * 2 ** attempt))
               if now() + sleep_for >= deadline:
                   raise
               sleep(sleep_for)
   ```
   The budget is refilled by successful calls (e.g. a token bucket crediting a fraction of a token per success), so retries stop when most calls fail.
5. **Add circuit breakers** where a dependency can fail persistently: open on error rate or slow-call rate over a window with a minimum request volume, half-open with limited probes. Define what the caller does while open (fallback, cached/stale response, degraded feature, fast error). A breaker without a defined open-state behaviour just changes the error message.
6. **Isolate with bulkheads**: separate connection pools, thread pools or concurrency limits per dependency (and per priority class), so one slow dependency cannot occupy all workers. Bound every queue.
7. **Shed load and apply backpressure**: admission control by concurrency limit (static or adaptive), reject early with 503/429 and `Retry-After` when queue wait would exceed the deadline, prioritise critical traffic, drop work whose deadline already passed. Prefer rejecting at the edge over timing out deep in the stack.
8. **Consider hedging** only for idempotent reads with long-tail latency: send a second request after a delay near a high percentile, cancel the loser, and count hedges against the retry budget.
9. **Design degradation explicitly**: which features can be turned off or served stale, who decides, and how users see it.
10. **Instrument**: per dependency, record attempts vs. logical calls, retry count, breaker state transitions, shed requests, pool saturation and timeout counts. Without these, the mechanisms are unobservable.
11. **Verify with fault injection** (below), then write up.

## Decision criteria

| Situation | Prefer | Avoid |
|---|---|---|
| Multi-hop call chain (A -> B -> C) | Deadline propagation; retries at one layer; budgets | Each layer retrying 3x (up to 27 calls to C per request) |
| Dependency is slow, not down | Timeout below caller budget + bulkhead + slow-call breaker | Long timeouts "to be safe" that pin threads |
| Dependency throttles with 429 | Honour `Retry-After`, client-side rate limit, retry budget | Immediate retries |
| Non-idempotent write times out | Return unknown-outcome to caller, reconcile via idempotency key or status query | Blind retry |
| Persistent failure, fallback exists | Circuit breaker + fallback/stale data | Retrying until timeout on every request |
| Persistent failure, no fallback | Fail fast with clear error; breaker to protect both sides | Queueing requests for later without bounds |
| Overload of own service | Concurrency limit + early rejection + priority | Unbounded queues, autoscaling as the only response |
| Long-tail latency on idempotent reads | Hedged requests within budget | Hedging writes |
| Synchronous call to an optional feature | Asynchronous or parallel with short timeout, degrade on failure | Putting it on the critical path |

Trade-off to state explicitly: every retry trades latency and dependency load for availability; every fallback trades correctness or freshness for availability. Make each trade per operation, not globally.

## Safety requirements

- Fault injection, chaos experiments and load tests run only against non-production environments unless a human explicitly approves scope, blast radius, abort criteria and timing for production.
- Changing timeouts, retries, breaker thresholds or mesh policy in shared or production configuration requires review; these settings can cause outages as easily as prevent them. Roll out gradually behind configuration with a rollback path.
- Never add retries to non-idempotent operations (payments, emails, order creation) without a deduplication mechanism; call this out as a blocker.
- Fallbacks must not bypass authorization or serve another tenant's cached data.

## Verification

1. **Unit-level**: test the retry policy with a fake clock and stub dependency: assert attempt counts, backoff bounds with jitter, no retry on non-retryable errors, total time within deadline, budget exhaustion stops retries.
2. **Integration fault injection** in a local or test environment, e.g. Toxiproxy or a mesh fault-injection rule (tools as examples): inject latency above the timeout, connection refusal, 503 bursts, 429 with `Retry-After`, and black-holed connections (no response). For each, record caller latency, error type and dependency request rate.
3. **Amplification check**: during an injected outage, dependency requests per logical request must stay at or below the designed bound (e.g. 1 + retry budget fraction), visible in metrics or proxy logs.
4. **Breaker behaviour**: show transitions closed -> open -> half-open -> closed and the fallback response while open.
5. **Bulkhead**: saturate one dependency and show requests that do not use it keep normal latency.
6. **Overload**: drive concurrency above the limit in a test environment; show early rejections with `Retry-After` and stable latency for admitted requests rather than collapse.
7. **Config audit**: list every timeout and retry setting found across code, client defaults, mesh and gateway, and show they are consistent with the deadline budget.

If an environment for fault injection is unavailable, deliver the test plan and the unit-level tests, and mark integration checks as not executed.

## Expected output

1. Failure-mode table per dependency (mode, detection, current behaviour, desired behaviour, mechanism, test).
2. Deadline budget for the critical path, with per-call timeouts and propagation method.
3. Retry policy per operation: retryable conditions, attempts, backoff and jitter, budget, the single layer that retries.
4. Breaker, bulkhead, shedding and degradation settings with the reasoning and the metrics they depend on.
5. Code or configuration changes, and settings to remove (duplicate retries, unbounded queues).
6. Verification evidence gathered, outstanding checks, and items needing human approval.

## Failure conditions

Stop and ask instead of guessing when:

- Idempotency of a write that would be retried cannot be established.
- No latency data exists and the deadline or SLO is unknown; propose how to measure instead of inventing timeouts.
- Retry or timeout behaviour is controlled by infrastructure you cannot inspect (managed gateway, another team's mesh policy).
- The requested change is a production fault injection or a production config change without an approved plan.
- Degradation choices (serving stale data, disabling a feature) are product decisions nobody has made.
