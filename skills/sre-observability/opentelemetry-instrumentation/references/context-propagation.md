# Context propagation and local verification

Primary sources: W3C Trace Context (https://www.w3.org/TR/trace-context/), W3C Baggage (https://www.w3.org/TR/baggage/), OTel propagators API (https://opentelemetry.io/docs/specs/otel/context/api-propagators/).

## Headers

- `traceparent`: `version-traceid-parentid-flags`, e.g. `00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01`. Flag `01` means sampled.
- `tracestate`: vendor-specific key/value list; pass through unchanged.
- `baggage`: application key/value pairs propagated to every downstream hop. Anything in baggage leaves your trust boundary with every outbound call - never put PII or secrets in it, and do not trust inbound baggage values.
- Configure with `OTEL_PROPAGATORS` (default `tracecontext,baggage` in most SDKs). Add `b3`/`b3multi` only when talking to B3-only peers.

## HTTP

Auto-instrumented servers extract and clients inject. Breaks usually come from: a custom HTTP client not covered by instrumentation, a proxy or gateway stripping unknown headers, or a different propagator on one side. Fix by instrumenting the client or calling the propagator's `inject` on the outbound header carrier.

Trust boundary: for requests from the public internet, consider not continuing an externally supplied trace (start a new root and attach the inbound context as a span link) so external callers cannot force sampling or pollute trace ids.

## Message queues

Produce side: start a PRODUCER span, `inject` the current context into message headers/attributes (Kafka record headers, AMQP headers, SQS message attributes, Pub/Sub attributes). Consume side: `extract` from the message headers, then start a CONSUMER span - as a child for single-message processing, or with links to each message context for batches. If the broker has no header support, carry `traceparent` in an envelope field and document it.

Check broker-specific limits (attribute count/size) and that retries/dead-letter re-publishing keep the headers.

## In-process async boundaries

Context lives in thread-local or async-local storage. It is lost when work hops to:
- thread pools / executors - wrap the task (Java `Context.current().wrap(runnable)`, or the agent's executor instrumentation);
- Python threads - copy with `contextvars.copy_context()` or use instrumented executors; asyncio tasks inherit contextvars at creation;
- Node - context managers based on AsyncLocalStorage cover most cases; callback-based libraries may need `context.with(...)`;
- Go - context is explicit: pass `ctx` through every call, never `context.Background()` mid-request.

## Minimal local Collector for inspection

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 127.0.0.1:4317
      http:
        endpoint: 127.0.0.1:4318
processors:
  batch: {}
exporters:
  debug:
    verbosity: detailed
service:
  pipelines:
    traces:  {receivers: [otlp], processors: [batch], exporters: [debug]}
    metrics: {receivers: [otlp], processors: [batch], exporters: [debug]}
    logs:    {receivers: [otlp], processors: [batch], exporters: [debug]}
```

Run with the Collector image or binary of the version the project uses; point the service at it with `OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:4318` (HTTP) and `OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf`. Exporter defaults for protocol differ by language; set it explicitly. Production pipelines add `memory_limiter` first and are out of scope here (`opentelemetry-collector-pipelines`).

## Typical break diagnosis

| Symptom | Likely cause |
|---|---|
| Downstream service starts new traces | Propagator mismatch, header stripped by proxy, client not instrumented |
| Consumer spans are roots | Context not injected into message headers or not extracted before span start |
| Spans present but parents missing | Parent span dropped by an inconsistent sampler, or exported by a process that crashed before flush |
| Child spans attached to the wrong request | Context leaked across pooled threads or reused async context |
| Traces end at process exit in short jobs | No `shutdown()`/`force_flush()` on the tracer provider before exit |
