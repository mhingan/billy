---
name: llm-cost-latency-optimization
description: Reduce LLM spend and latency without silent quality loss - measure tokens, TTFT and p95 first, then apply prompt caching, context trimming, model routing, batching, streaming and output limits behind eval gates. Use when LLM bills or response times are too high.
license: MIT
metadata:
  title: LLM Cost and Latency Optimization
  version: "0.1.0"
  status: experimental
  tags: llm, cost, latency, prompt-caching, model-routing, evals
  tested-with: claude-code
---

# LLM Cost and Latency Optimization

## Purpose

LLM cost and latency problems are usually diagnosed by intuition ("the prompt is too long", "use a smaller model") and fixed by changes that quietly lower answer quality. Cost is a function of input, cached and output tokens per request times request volume; latency is a function of queueing, prompt processing (time to first token) and output length. This Skill measures those components first, attacks the dominant one, and gates every change on an evaluation set so savings are never bought with unmeasured regressions.

## When to use

- LLM API spend is growing faster than usage, or a budget/unit-economics target exists.
- Responses are slow: high time to first token (TTFT), long total generation time, or bad p95/p99.
- Evaluating prompt caching, a cheaper or smaller model, routing between models, batch processing or response caching.
- Reviewing a change that alters prompts, context assembly, model choice or `max_tokens` for cost reasons.

Do not use for: designing the routing classifier itself in depth (`llm-model-routing`), prompt authoring for quality (`prompt-engineering-systems`), building the tracing/metrics pipeline (`llm-observability`), retrieval quality (`rag-retrieval-engineering`), or general application caching (`caching-strategy-design`).

## Scope and boundaries

In scope: measurement plan, token and latency breakdown, cost modelling, caching (provider prompt caching and application response caching), context reduction, routing and cascades, batching, streaming, output length control, concurrency/rate-limit effects, eval gates and rollout.
Out of scope: negotiating contracts, choosing a vendor on non-technical grounds, fine-tuning programs, GPU serving infrastructure for self-hosted models (mention only as an option).

## Preconditions

Inspect before proposing anything:

1. Current usage data per call site: input tokens, cached tokens, output tokens (including reasoning/thinking tokens where the provider bills them as output), request counts, model, and latency (TTFT, total, p50/p95/p99). Use provider usage fields from responses or logs, not estimates. If there is no per-call-site data, the first deliverable is instrumentation.
2. Current prices from the user's own contract or the provider's current pricing page. Never rely on remembered prices; they change and differ by tier and region.
3. The quality bar: an existing eval set, golden answers, human review rubric or production quality signals (thumbs, escalations, task success). If none exists, building a minimal one comes before any optimization that can change outputs.
4. Prompt structure: which parts are static (system prompt, tool definitions, few-shot examples, documents) and which vary per request, and in what order they are assembled.
5. Latency requirements per call site: interactive (user waiting), near-real-time, or offline/background.
6. Provider features actually available on the account and SDK version: prompt caching mechanics (automatic vs explicit markers, minimum cacheable length, TTL, cache-write pricing), batch APIs, streaming, structured output. These differ by provider and change over time; read the provider's current documentation.

## Workflow

1. **Build the baseline table** per call site: volume, mean and p95 input/cached/output tokens, TTFT and total latency p50/p95, cost per request, and quality score. Use [references/measurement-and-levers.md](references/measurement-and-levers.md) for definitions.
2. **Model the cost** with `python3 scripts/cost_model.py PRICES.json REQUESTS.csv` using the user's prices and the measured token counts. The example files in `assets/` are illustrative numbers only. Rank call sites by total cost and by latency impact; work on the top contributors only.
3. **Identify the dominant component** per call site: input-heavy (long context, repeated documents), output-heavy (verbose answers, reasoning tokens), volume-heavy (many small calls), or latency-bound by queueing/rate limits.
4. **Pick levers** with the decision table below. Write each as a hypothesis with an expected effect computed from the cost model (add the candidate as a `scenario` in the requests file).
5. **Restructure for prompt caching** when a large stable prefix exists: put static content first (tools, system prompt, examples, shared documents), variable content last, and keep the prefix byte-stable (no timestamps, request ids or reordered tool lists in it). Measure the actual cache hit ratio from usage fields afterwards.
6. **Trim context**: remove unused tools and instructions, cap conversation history (summarise or window), retrieve fewer but better chunks, strip boilerplate from documents. Each removal is an output-changing edit and goes through the eval gate.
7. **Control output length**: set `max_tokens` per call site from the observed distribution, ask for the format actually consumed (fields, not prose), use stop sequences, and bound reasoning effort where the provider exposes it. Detect truncation (finish/stop reason) and treat it as a failure, not a shorter answer.
8. **Route by difficulty**: send easy, well-defined tasks to a cheaper/faster model and keep hard ones on the stronger model, using rules, a classifier or a cascade with a verifiable acceptance check. Measure quality per route, not only in aggregate.
9. **Batch and parallelise**: move non-interactive work to provider batch APIs where offered (they trade latency for price on some providers), combine many tiny classification calls into one structured call when the eval shows no loss, and parallelise independent calls within rate limits.
10. **Stream** interactive responses to cut perceived latency; it does not reduce total generation time or cost.
11. **Cache responses** at the application layer only for deterministic, non-personal, repeatable requests: exact-match keys including model, prompt version and all inputs; tenant-scoped; TTL and invalidation defined. Treat semantic (similarity) caching as a quality-affecting change that needs its own eval.
12. **Gate and roll out**: run the eval set for every change, compare against baseline with the acceptance threshold agreed up front, then canary or shadow in production with quality and cost metrics side by side. Revert on regression.

## Decision criteria

| Observation | Prefer | Avoid |
|---|---|---|
| Large identical prefix across requests (system prompt, tools, documents) | Provider prompt caching with stable prefix ordering | Rebuilding the prefix with volatile content first |
| Prefix reused rarely within the cache TTL | Skip caching (cache writes may cost more than plain input on some providers) | Enabling caching everywhere by default |
| Input dominated by retrieved chunks | Fewer, better-ranked chunks; dedupe; shorter chunk text | Blind truncation that drops the answer-bearing chunk |
| Long multi-turn history | Rolling window plus summary of older turns, eval-checked | Sending full history forever |
| Output dominates cost or latency | `max_tokens`, terse structured format, lower reasoning effort where available | Instructing "be brief" with no measurement |
| Mixed easy/hard traffic | Routing or cascade with per-route quality metrics | Downgrading the whole call site to a small model |
| Offline or nightly workloads | Batch API or off-peak queue | Running them through the interactive path |
| User waiting on a long answer | Streaming, plus earlier first token via shorter prefix processing | Treating streaming as a cost reduction |
| Repeated identical requests, no personal data | Exact-match response cache keyed on model + prompt version + inputs | Global semantic cache shared across tenants |
| p95 latency dominated by 429/retries | Concurrency limits, backoff with jitter, quota increase, provider-side priority tiers if offered | Adding more parallel retries |
| No eval set exists | Build a small representative eval first | Shipping any output-changing optimization |

Trade-off to state explicitly: every lever except pure caching of identical prefixes and pure transport changes can change outputs. Report savings and quality deltas together, and let the owner choose the trade.

Default order when several levers apply, lowest quality risk first:

1. No output change: streaming, rate-limit/backoff fixes, byte-stable prefix caching, batch API for offline work.
2. Output length and format limits (watch truncation).
3. Context trimming (history, retrieval, unused tools).
4. Routing or model changes, per route with quality metrics.
5. Semantic response caching, last and narrowly scoped.

## Safety requirements

- Never trade quality silently: no change to model, prompt, context, `max_tokens` or routing reaches production without eval results compared to baseline and an owner decision when quality drops.
- Response caches must never serve one user's or tenant's content to another: include tenant/user scope in the key where outputs can contain personal data, or do not cache.
- Do not log full prompts or completions containing personal data to new sinks for measurement without data-owner approval; prefer token counts and hashes.
- Do not change production model routing, rate limits, batch jobs or provider account settings without explicit human approval.
- Do not print API keys found in config while inspecting the setup.
- Do not present cost projections as facts: they depend on the user-supplied prices and measured distributions; state both.

## Verification

1. **Baseline and after** tables from the same measurement window length and traffic mix, from provider usage fields or the application's telemetry, with p50/p95 latency and cost per request.
2. **Cost model output** from `scripts/cost_model.py` showing baseline vs candidate scenarios, with the prices file named and its source and date stated by the user.
3. **Cache effectiveness**: cached-token ratio from response usage fields (e.g. cached/cache-read token counts) over real traffic, not assumed.
4. **Eval results**: score per scenario on the same eval set, with sample size and the pre-agreed threshold; include failure examples, not only averages. For routing, report quality per route.
5. **Truncation check**: share of responses ending on the length limit before and after output-length changes.
6. **Production canary**: cost and quality metrics for canary vs control over a defined period.

If measurements or evals cannot be run in the current environment, deliver the measurement plan and mark every saving as an unverified estimate.

## Expected output

1. Baseline table per call site (volume, tokens by kind, latency p50/p95, cost, quality).
2. Ranked list of cost and latency contributors.
3. Proposed changes, each with: lever, hypothesis, modelled saving (from the cost model with the user's prices), quality risk, eval result or eval plan, rollout and revert plan.
4. Cost model inputs and output (scenarios compared).
5. Instrumentation gaps to close.
6. Decisions needing owner approval (quality trade-offs, production config changes).

## Failure conditions

Stop and ask instead of guessing when:

- No usage data exists and the user wants savings numbers now: deliver the measurement plan and label any figure as an estimate.
- Prices are not supplied and cannot be read from the user's contract or a current pricing source they confirm.
- There is no quality signal at all and the change alters outputs.
- The eval shows a quality drop and no owner has accepted the trade-off.
- Optimization would require sending data to a different provider or region than currently approved.
