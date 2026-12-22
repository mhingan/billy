# Span design and semantic conventions

Semantic conventions are versioned and some areas (messaging, GenAI, parts of database) were still evolving at the time of writing. Check the convention version the project's instrumentation libraries emit, and the primary source at https://opentelemetry.io/docs/specs/semconv/ before relying on an attribute name.

## Span names

- Low cardinality, describing the operation class, not the instance.
- HTTP server: `{method} {route}` using the route template, e.g. `GET /orders/{id}`. If no route template is known, `{method}` alone is better than the raw path.
- HTTP client: `{method}` (optionally with a URL template if the client knows it).
- Database: operation and target, e.g. `SELECT orders`; never the full SQL.
- Messaging: `{operation} {destination}`, e.g. `publish orders.created`; use the destination template if names contain ids.
- Manual business spans: verb-object, e.g. `checkout.reserve_inventory`.

## Span kinds

| Kind | Use for |
|---|---|
| SERVER | Handling an inbound synchronous request |
| CLIENT | Making an outbound synchronous request |
| PRODUCER | Creating/sending a message for later processing |
| CONSUMER | Receiving/processing a message |
| INTERNAL | In-process work with no remote party |

Backends derive service maps and latency breakdowns from kinds; a CLIENT span without the matching SERVER span on the other side signals a propagation break or an uninstrumented dependency.

## Commonly used stable HTTP attributes (HTTP conventions v1.23+)

`http.request.method`, `http.response.status_code`, `http.route`, `url.scheme`, `url.path`, `url.query` (sensitive, often omit), `url.full` (client side; strip credentials and sensitive query params), `server.address`, `server.port`, `network.protocol.version`, `error.type`.

Older instrumentation emits pre-stable names (`http.method`, `http.status_code`, `http.url`). Some SDKs support a transition switch (`OTEL_SEMCONV_STABILITY_OPT_IN`, e.g. `http` or `http/dup`); check the language's instrumentation docs. Dashboards and alerts may depend on the old names, so a switch is a coordinated change.

## Attributes vs events vs links

- **Attribute**: describes the whole span; filterable. Keep values bounded in size; set at start when the sampler may use them.
- **Event**: a timestamped occurrence inside the span (retry attempt, cache miss, exception). Exceptions use the exception event (`exception.type`, `exception.message`, `exception.stacktrace`).
- **Link**: relates a span to other span contexts that are not its parent - batch consumers, fan-in, or a new trace started intentionally from an untrusted inbound request.

## Status and errors

- Set status `ERROR` with a short description when the operation failed from the perspective of that span; record the exception as an event.
- HTTP: 5xx on SERVER spans is an error; 4xx on SERVER spans is usually not (the server behaved correctly); 4xx on CLIENT spans is an error for the caller. Follow the convention, then adjust deliberately.
- Leave status `UNSET` for success unless the code explicitly needs `OK`.

## Metric naming and units

- Use semantic-convention names where defined: `http.server.request.duration` (histogram, seconds), `http.client.request.duration`, `db.client.operation.duration` (check version).
- Units as UCUM strings: `s`, `ms`, `By`, `{request}`. Prefer seconds for new duration histograms per current conventions.
- Bucket boundaries must cover the expected range; default SDK buckets may be in a different unit than the instrument. Set explicit boundaries via a View when needed.

## Cardinality budget worksheet

For every metric: product of distinct values of all attributes = series count per resource. Example: method (5) x route (40) x status class (5) = 1000 series per pod. Adding `status_code` instead of class, or a tenant id, multiplies that. Write the bound down in the output.
