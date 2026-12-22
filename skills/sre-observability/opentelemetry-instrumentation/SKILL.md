---
name: opentelemetry-instrumentation
description: Instrument services with OpenTelemetry traces, metrics and logs - auto vs manual spans, semantic conventions, W3C context propagation over HTTP and queues, cardinality, sampling and PII control. Use when adding or reviewing telemetry code.
license: MIT
metadata:
  title: OpenTelemetry Instrumentation
  version: "0.1.0"
  status: experimental
  tags: opentelemetry, tracing, metrics, observability, context-propagation, sampling
  tested-with: claude-code
---

# OpenTelemetry Instrumentation

## Purpose

Most broken telemetry is not missing telemetry: it is traces that stop at the first queue, spans named `GET /users/8812341`, a metric with a `user_id` label that bankrupts the metrics backend, sampling that keeps the boring 99% and drops the errors, and email addresses in span attributes. This Skill turns "add observability" into instrumentation that produces connected traces, bounded-cardinality metrics and correlated logs, and proves it by inspecting exported data locally before anything reaches a shared backend.

## When to use

- Adding OpenTelemetry (OTel) SDKs, auto-instrumentation agents or manual spans to a service.
- Traces are broken across a service boundary, a message queue, a thread pool or an async task.
- Reviewing instrumentation code for naming, attribute choice, cardinality, sampling or PII.
- Choosing what becomes a span, a span event, a metric or a log record.

Do not use for: Collector deployment topology, pipelines and scaling (`opentelemetry-collector-pipelines`), defining SLOs and error budgets (`slo-sli-error-budget-design`), alert tuning (`alert-noise-reduction`), or LLM-specific traces and token accounting (`llm-observability`).

## Scope and boundaries

In scope: SDK and agent setup inside the application, resource attributes, span design, semantic conventions, propagation, metric instruments and views, log correlation, sampler choice, minimal Collector config for local verification, telemetry PII review.
Out of scope: vendor backend configuration, dashboards, retention and billing contracts, changing production Collector or sampling config (needs owner approval).

## Preconditions

Inspect before writing code:

1. Language, runtime and framework versions, and which OTel packages are already present (`package.json`, `pyproject.toml`/`requirements*.txt`, `go.mod`, `pom.xml`/`build.gradle`). OTel API/SDK/instrumentation packages have version-coupling rules per language; read the project's pinned versions instead of assuming the latest.
2. Existing telemetry: another tracing library (OpenTracing, vendor agent, Zipkin/B3 headers), existing Prometheus metrics, structured logging setup. Two agents in one process usually double-instrument.
3. Where telemetry goes: OTLP endpoint (Collector or vendor), protocol (gRPC on 4317 or HTTP/protobuf on 4318 by convention), and who owns sampling - SDK, Collector, or both.
4. Every inbound and outbound boundary: HTTP servers/clients, gRPC, message brokers (Kafka, RabbitMQ, SQS, Pub/Sub), schedulers/cron, thread pools, async runtimes.
5. Upstream and downstream propagation format: W3C Trace Context (`traceparent`/`tracestate`), B3, or a vendor format. A mismatch silently breaks traces at that hop.
6. Data classification for anything that could land in attributes: URLs with query strings, headers, SQL text, message payloads, user identifiers.

## Workflow

1. **Define the questions telemetry must answer** (e.g. "which dependency makes checkout p99 slow", "how many messages are dead-lettered per queue"). Instrument for those; do not span every function.
2. **Set the resource** once per process: `service.name` (mandatory, stable, low-cardinality), `service.version`, `deployment.environment.name` (older conventions use `deployment.environment`), plus host/k8s/cloud detectors. Prefer `OTEL_SERVICE_NAME` and `OTEL_RESOURCE_ATTRIBUTES` env vars over hardcoding.
3. **Start with auto-instrumentation** for frameworks and clients (Java agent, `opentelemetry-instrument` for Python, `@opentelemetry/auto-instrumentations-node`, .NET auto-instrumentation; Go relies on per-library instrumentation packages). Disable instrumentations that are noisy or duplicate existing ones.
4. **Add manual spans only where auto-instrumentation is blind**: business operations spanning several calls, batch loops, cache decisions, custom protocols. Follow [references/span-design-and-conventions.md](references/span-design-and-conventions.md) for names, kinds, attributes vs events, status and errors.
5. **Propagate context across every boundary** using the patterns in [references/context-propagation.md](references/context-propagation.md): HTTP via the configured propagator, queues by injecting into message headers on produce and extracting on consume, thread pools and async tasks by carrying the current context explicitly.
6. **Choose metric instruments deliberately**: counter for monotonic counts, up-down counter for in-flight/queue depth, histogram for durations and sizes (with bucket boundaries that fit the latency range), observable gauge for sampled state. Use semantic-convention metric names where they exist (e.g. `http.server.request.duration`).
7. **Bound cardinality** before shipping: list every attribute on every metric with its maximum distinct values; drop or bucket anything unbounded with attribute allowlists or SDK Views. High-cardinality detail belongs on spans or logs, not metric attributes.
8. **Correlate logs**: inject `trace_id` and `span_id` into structured logs (log bridge/appender or logging instrumentation), keep log severity meaningful, do not duplicate every span as a log line.
9. **Pick sampling** with the decision table below; make the root decide (`parentbased_*` samplers) so a trace is kept or dropped consistently.
10. **Handle process lifecycle**: short-lived jobs, CLIs, serverless handlers and pre-fork servers need explicit `force_flush()`/`shutdown()` on the providers, or SDK initialisation after fork; otherwise the last spans are silently lost.
11. **Scrub PII and secrets** at the source first (do not record it), then add a Collector processor as defence in depth (attributes/redaction/transform processors, availability depends on the Collector distribution).
12. **Verify locally** as described below, then produce the output.

## Decision criteria

| Question | Prefer | Avoid |
|---|---|---|
| Signal for "how many / how long, aggregated" | Metric (counter/histogram) | Counting spans in the backend as the only source of rates |
| Signal for "what happened in this one request" | Span with attributes; span event for point-in-time occurrences inside it | Metrics with request-level labels |
| Detail that varies per request (ids, query, user) | Span attribute or log field, subject to PII review | Metric attribute |
| Something happened at an instant inside a span (retry, cache miss, exception) | Span event (`span.recordException` / `record_exception` for errors) | A zero-duration child span per occurrence |
| Searchable dimension for filtering traces | Span attribute | Span event attribute (many backends index events poorly) |
| Framework/client coverage | Auto-instrumentation | Hand-written spans duplicating it |
| Business operation spanning several calls | Manual INTERNAL span around them | One span per function |
| Batch consumer handling many messages | One span per message or batch span with span links to each producer context | Making the batch a child of one arbitrary message |
| Low traffic, need every trace | `parentbased_always_on` | Ratio sampling that hides rare paths |
| High traffic, uniform interest | Head sampling `parentbased_traceidratio` (set `OTEL_TRACES_SAMPLER_ARG`) | Per-service independent ratios (breaks traces) |
| Must keep all errors and slow traces | Tail sampling in a Collector tier that sees whole traces (needs trace-id-aware routing when scaled out) | Assuming head sampling can see the outcome |
| Unknown cardinality attribute on a metric | Drop via View until bounded | Shipping and "watching the bill" |

Trade-off to state: tail sampling keeps the interesting traces but costs memory, latency of export decisions and an extra stateful tier; head sampling is cheap and stateless but blind to outcome.

## Safety requirements

- Never record secrets or credentials in telemetry: `Authorization`, `Cookie`, `Set-Cookie`, API keys, tokens in URLs, connection strings. Header capture must be allowlist-based.
- Treat user identifiers, emails, IPs, full URLs with query strings, request/response bodies, SQL with literals and message payloads as personal or sensitive data: do not add them without a documented need and data-owner approval; prefer hashed or bucketed forms where correlation is required, and note that hashing low-entropy values is reversible.
- Do not change shared or production Collector configs, sampling rates or exporter endpoints without approval from the owning team; a sampling change can multiply ingest cost or remove the data an on-call engineer relies on.
- Do not print exporter API keys or OTLP auth headers found in env/config while inspecting setup.
- Instrumentation must not change application behaviour: no exceptions escaping from telemetry code, no blocking exporters on the request path (use batch processors), bounded queues.

## Verification

Provide evidence from exported data, not from reading code:

1. **Console/debug export**: run the service with `OTEL_TRACES_EXPORTER=console` (and `OTEL_METRICS_EXPORTER=console`, `OTEL_LOGS_EXPORTER=console` where the SDK supports it), or a local Collector with the `debug` exporter (older Collector releases call it `logging`) at `verbosity: detailed`. A minimal config is in [references/context-propagation.md](references/context-propagation.md).
2. **Trace continuity**: exercise one request that crosses each boundary (HTTP hop, queue produce/consume, async task). Show that all spans share one `trace_id` and that each child's `parent_span_id` matches a real span. A local Jaeger or similar all-in-one container is acceptable as a viewer.
3. **Propagation on the wire**: show the `traceparent` header on an outbound HTTP request (e.g. against a local echo server) and in message headers on the broker, in the format `00-<32 hex trace-id>-<16 hex parent-id>-<2 hex flags>`.
4. **Conventions**: span names are low-cardinality (`GET /users/{id}`, not the raw path); span kinds are correct (SERVER/CLIENT, PRODUCER/CONSUMER); errors set span status to error and record the exception.
5. **Cardinality**: list exported metric attribute sets from the console output; confirm none contains ids, raw URLs or free text.
6. **PII**: grep the captured local export for known test PII values (seed a fake email/token in the test request) and confirm they are absent.
7. **Sampling**: with the chosen sampler, show that a child service honours the parent's sampled flag (flag `01` vs `00`).
8. **Tests**: where the SDK provides an in-memory span exporter, add a unit test asserting span names, kinds, key attributes and parent-child links for the instrumented path.

If a check cannot be run here (no broker, no container runtime), say which and why; do not claim it passed.

## Expected output

1. Telemetry goals and the signals chosen for each.
2. Resource attributes and SDK/agent configuration (env vars or code), with package versions.
3. Instrumentation changes: auto-instrumentation enabled/disabled, manual spans with names, kinds, attributes, events.
4. Propagation design per boundary, including propagator format.
5. Metric list: name, instrument, unit, attributes with cardinality bound.
6. Sampling decision and where it is applied.
7. PII/secret review: attributes considered and excluded, scrubbing rules.
8. Verification evidence actually gathered, and checks still outstanding; items needing owner approval.

## Failure conditions

Stop and ask instead of guessing when:

- Upstream or downstream systems use an unknown or vendor-specific propagation format and the owners cannot confirm it.
- A requested attribute or log field contains personal data and no data-owner decision exists.
- Sampling is already applied somewhere else (vendor agent, Collector, load balancer) and the combined effect is unclear.
- Two instrumentation stacks would run in one process and removing one affects dashboards or alerts owned by others.
- The required telemetry cannot be produced without a behaviour change or measurable latency cost on the hot path.
- The OTel package versions in use are mutually incompatible or unsupported for the runtime, and upgrading them is outside the agreed change.
