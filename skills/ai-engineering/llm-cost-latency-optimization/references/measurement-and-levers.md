# Measurement definitions and lever notes

## What to record per request

| Field | Source | Notes |
|---|---|---|
| call_site / feature | application | The unit you optimise; one model call path |
| model and prompt version | application | Needed to attribute changes |
| input tokens | provider usage field | Check whether the provider's count includes cached tokens or reports them separately |
| cached / cache-read tokens | provider usage field | Basis for the real cache hit ratio |
| cache-write tokens | provider usage field, if any | Some providers price cache writes above normal input |
| output tokens | provider usage field | Reasoning/thinking tokens may be billed as output even when not returned; check the provider |
| finish/stop reason | response | Length-limited stops are truncation |
| queue/wait time | application | Time spent before the request is sent (local queues, rate limiters) |
| TTFT | streaming client | Time from send to first content token |
| total latency | application | Send to last token |
| retries and status codes | application | 429/5xx inflate latency and sometimes cost |
| quality signal | eval or production | Score, task success, escalation, feedback |

Compute p50/p95/p99 per call site, not globally; a global p95 mixes unrelated workloads.

## Latency components

- **Queueing**: client-side rate limiters, concurrency caps, provider throttling. Visible as wait time and 429s.
- **Prompt processing**: grows with uncached input length; dominates TTFT for long contexts. Prompt caching and shorter context reduce it.
- **Generation**: roughly proportional to output tokens, generated sequentially. Output length control and smaller/faster models reduce it.
- **Network and tool round trips**: multi-step agents multiply every component by the number of turns; fewer turns often beat faster turns.

## Prompt caching checklist

- Static content first, in a fixed order; serialise tool definitions deterministically.
- No timestamps, UUIDs, user names or A/B flags inside the cached prefix.
- Confirm the prefix exceeds the provider's minimum cacheable length.
- Confirm request spacing fits the cache lifetime; otherwise hits will be rare.
- Measure hit ratio from usage fields after deploy; a ratio far below expectation usually means a volatile byte in the prefix.

## Routing and cascades

- **Rules**: route by task type or input size when the boundary is crisp.
- **Classifier**: a cheap model or heuristic predicts difficulty; measure misroute rate on labelled data.
- **Cascade**: try the cheap model, accept only if a verifiable check passes (schema valid, tests pass, confidence/agreement criterion), otherwise escalate. Total cost includes the failed cheap attempts; total latency includes them too.

## Eval gate

- Fix the eval set and the acceptance threshold before running the candidate.
- Report the per-item diff, not only the mean; inspect regressions manually.
- Small eval sets have wide uncertainty; avoid declaring parity on a handful of examples.
- Re-run the gate when the provider updates a model version behind the same alias.

## Cost model inputs (scripts/cost_model.py)

Prices file: per-model `input`, `output`, optional `cached_input`, `cache_write`, all per `unit_tokens` (default one million), from the user's current pricing. Requests file: one row per request or per aggregated request class with `count`, grouped by `scenario`. Encode each candidate optimization as a scenario with the token counts you measured or expect, then compare against the baseline scenario.
