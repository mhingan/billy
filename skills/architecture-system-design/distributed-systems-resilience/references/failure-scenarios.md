# Failure scenarios

Use one row per dependency and failure mode in the failure-mode table. The "injection" column describes how to reproduce the scenario in a test environment; tools named are examples.

## Catalogue

| Scenario | How it presents to the caller | Typical bad reaction | Mechanisms | Injection |
|---|---|---|---|---|
| Dependency down, refusing connections | Fast connection errors | Tight retry loop; log flood | Bounded retries with backoff, breaker, fallback | Stop the process; proxy returns RST |
| Black hole (packets dropped) | Hangs until timeout | No connect/read timeout; threads pinned forever | Connect timeout, request timeout, deadline, bulkhead | Proxy accepts and never responds; firewall drop rule |
| Slow dependency (brown-out) | Latency rises, few errors | Timeouts above caller budget, pool exhaustion, retries increase load | Timeout from measured percentiles, slow-call breaker, bulkhead, hedging for idempotent reads | Inject fixed and variable latency |
| Partial failure (some 5xx) | Error rate rises on a fraction of calls | Retrying everything at every layer | Single-layer retry, retry budget, breaker on error rate | Proxy returns 503 for N% of requests |
| Throttling | 429 / `RESOURCE_EXHAUSTED`, maybe `Retry-After` | Immediate retry, synchronised clients | Honour `Retry-After`, client-side rate limiting, jitter | Stub returns 429 with header |
| Overload of own service | Queue growth, rising latency for everyone | Unbounded queues, accepting work past its deadline | Concurrency limit, early rejection, priority shedding, drop expired work | Load test above capacity |
| Retry storm after recovery | Dependency recovers then collapses again | All clients retry in lockstep | Jitter, retry budgets, breaker half-open probes, slow start | Restart dependency during load |
| Thundering herd on cold cache | Cache flush or expiry sends all traffic to origin | Origin overload | Request coalescing, staggered TTL, stale-while-revalidate | Flush cache under load |
| Timeout on non-idempotent write | Unknown outcome: may have committed | Blind retry creates duplicate | Idempotency key, status query, reconciliation | Delay response after commit beyond client timeout |
| Network partition between zones | Some instances reachable, some not | Split behaviour, stale reads treated as fresh | Zone-aware routing, outlier ejection, explicit consistency choice | Block traffic between subnets in test env |
| Dependency returns wrong/corrupt data | Successful status, bad payload | Propagating garbage, caching it | Response validation, contract tests, do not cache invalid | Stub returns schema-violating body |
| DNS or service discovery failure | Resolution errors or stale endpoints | Process crash, no cached resolution | Resolver caching with bounded TTL, retries on resolve | Point resolver to failing server |
| Connection pool exhaustion | Pool-acquire waits, then timeouts | Pool wait not counted in budget | Pool-acquire timeout, per-dependency pools, size from concurrency x latency | Hold connections open in test |
| Long GC pause or CPU starvation in caller | Self-inflicted timeouts on many calls | Treating as dependency failure, opening breakers | Monitor caller saturation; breaker windows with minimum volume | CPU stress in test container |
| Clock skew | Token expiry, deadline miscalculation | Absolute deadlines across hosts | Propagate relative remaining time, tolerate skew | Offset container clock |

## Failure-mode table template

| Dependency | Operation | Idempotent | Failure mode | Detection signal | Current behaviour | Desired behaviour | Mechanism | Test |
|---|---|---|---|---|---|---|---|---|
| payments-api | POST /charges | with key | slow (p99 > budget) | client timeout counter | 30 s default timeout, 3 SDK retries | 800 ms attempt timeout, 1 retry with same key, then unknown-outcome | timeout, idempotency key, breaker | inject 2 s latency |

## Retry amplification

With r attempts per layer and k layers that each retry independently, a single failing leaf can receive up to r^k requests per user request. Two mitigations compose: retry at one layer only, and a retry budget that caps retries to a fraction of normal traffic so the worst case during an outage is bounded by that fraction rather than by r^k.

## Backoff with full jitter

```
sleep = random_uniform(0, min(cap, base * 2 ** attempt))
stop if elapsed + sleep + attempt_timeout > remaining_deadline
```

Jitter decorrelates clients so recovery is not met by synchronised retry waves. See the AWS Architecture Blog post "Exponential Backoff And Jitter" for a comparison of jitter variants.

## Primary sources

- Google SRE book, chapter "Handling Overload" and "Addressing Cascading Failures": https://sre.google/sre-book/addressing-cascading-failures/
- gRPC deadlines guide: https://grpc.io/docs/guides/deadlines/
- RFC 9110 section on `Retry-After`: https://www.rfc-editor.org/rfc/rfc9110#field.retry-after
