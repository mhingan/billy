---
name: api-contract-first-design
description: Design an API as a reviewed machine-readable contract (OpenAPI, AsyncAPI or protobuf) before code - resource modeling, error model, pagination, linting and breaking-change gates in CI. Use when designing a new API or reviewing a contract change.
license: MIT
metadata:
  title: API Contract-First Design
  version: "0.1.0"
  status: experimental
  tags: api, openapi, asyncapi, protobuf, contract-first, linting
  tested-with: claude-code
---

# API Contract-First Design

## Purpose

APIs designed by writing handlers first tend to leak storage models, return inconsistent errors, paginate three different ways and break clients silently because nobody diffed the surface. Contract-first inverts the order: the contract (OpenAPI for HTTP, AsyncAPI for message-driven interfaces, protobuf for gRPC) is the reviewed artefact, linted against a style guide and diffed for breaking changes in CI; server stubs, clients, mocks and documentation are derived from it. This Skill produces that contract and the gates that keep it honest.

## When to use

- Designing a new HTTP, gRPC or event interface that other teams, services, mobile apps or third parties will consume.
- Reviewing a pull request that changes an `openapi.yaml`, `asyncapi.yaml` or `.proto` file, or handler code that implicitly changes the public surface.
- Introducing contract linting or breaking-change detection into a repository.
- Standardising an error model, pagination scheme or naming conventions across existing endpoints.

Do not use for: choosing a versioning scheme, deprecation timelines or running multiple versions side by side (use `api-versioning-strategy`); general compatibility policy for libraries and data formats (`backward-compatibility`); designing event topology, choreography or broker choice (`event-driven-architecture`); webhook delivery guarantees (`webhook-reliability`); retry-safe write semantics in depth (`idempotency-engineering`).

## Scope and boundaries

In scope: resource and operation modeling, schema design, error model, pagination/filtering/sorting conventions, idempotency and concurrency headers at the contract level, lint ruleset, breaking-change classification and CI gating, mock servers and contract tests derived from the spec.
Out of scope: authentication protocol design (only declare security schemes), gateway/infra configuration, performance tuning of handlers, publishing the API to external developer portals.

## Preconditions

Inspect before proposing anything:

1. Existing contracts: search for `openapi`, `swagger`, `asyncapi`, `*.proto`, `buf.yaml`, generated client directories. Note spec version (OpenAPI 3.0 vs 3.1 differ in JSON Schema alignment, e.g. `nullable` vs `type: [x, "null"]`).
2. Whether the repo is code-first today (annotations generating a spec) or spec-first; which generators are in use and whether generated code is committed.
3. Consumers: internal services, browsers, mobile apps with slow upgrade cycles, external partners. The slowest-upgrading consumer sets the compatibility bar.
4. Existing conventions to stay consistent with: casing, ID format, timestamp format, error body shape, pagination style, envelope or no envelope.
5. CI system and where a lint/diff gate can run against the base branch's version of the contract.

## Workflow

1. **Write the use cases first**: list consumer tasks ("list a customer's open invoices newest first", "cancel an order idempotently"). Each operation must trace to one; operations with no consumer are not added.
2. **Model resources, not tables**. Name nouns from the domain; hide join tables, internal flags and storage IDs. Decide identifier format (opaque strings recommended; never expose auto-increment IDs if enumeration matters). Model state changes that are not CRUD as sub-resources or explicit actions (`POST /orders/{id}/cancellation`) rather than overloading `PATCH` with side effects.
3. **Define operations** with method semantics that match HTTP (safe, idempotent: `GET`, `PUT`, `DELETE`; `POST` is not idempotent unless an idempotency key is honoured). For gRPC, follow resource-oriented naming (`GetX`, `ListX`, `CreateX`, `UpdateX` with a field mask). For AsyncAPI, define channels, message schemas, and which side publishes.
4. **Design schemas for evolution**: separate request and response schemas where read-only fields differ; mark required fields deliberately (adding a required request field later is breaking); prefer `string` enums documented as open-ended for responses (clients must tolerate unknown values); RFC 3339 timestamps in UTC; money as integer minor units plus currency code, or decimal string. In protobuf, never reuse or renumber field tags; `reserved` removed tags and names.
5. **Adopt one error model**. For HTTP, use RFC 9457 Problem Details (`application/problem+json`, obsoletes RFC 7807): `type` (stable URI identifying the problem class), `title`, `status`, `detail`, `instance`, plus documented extension members such as `errors[]` for field-level validation. Clients branch on `type`, never on `detail` text. For gRPC, use canonical status codes plus `google.rpc` error details. See [references/contract-conventions.md](references/contract-conventions.md).
6. **Choose pagination** using the decision table below; specify the page-size default and maximum, sort stability (a unique tiebreaker), and the behaviour on invalid or expired cursors.
7. **Declare cross-cutting headers**: `Idempotency-Key` on non-idempotent creates, `ETag`/`If-Match` for optimistic concurrency, rate-limit and `Retry-After` responses, correlation ID. Document every non-2xx response each operation can return.
8. **Lint the contract** with a ruleset committed to the repo, e.g. Spectral (`spectral lint openapi.yaml --ruleset .spectral.yaml`) for OpenAPI/AsyncAPI, or `buf lint` for protobuf. Start from the tool's recommended ruleset and add house rules (problem+json on 4xx/5xx, `operationId` present, max page size declared). Tools named here are examples; use what the repo already has.
9. **Gate breaking changes in CI** by diffing the PR contract against the base branch, e.g. `oasdiff breaking base.yaml head.yaml --fail-on ERR` for OpenAPI or `buf breaking --against '.git#branch=main'` for protobuf. Classify with [references/breaking-change-rules.md](references/breaking-change-rules.md). A detected break either gets redesigned as additive or is routed to `api-versioning-strategy`. Example CI job (GitHub Actions syntax; adapt to the repo's CI and pin tool versions):
   ```yaml
   contract:
     runs-on: ubuntu-latest
     steps:
       - uses: actions/checkout@v4
         with: {fetch-depth: 0}
       - run: git show origin/main:api/openapi.yaml > /tmp/base.yaml
       - run: npx @stoplight/spectral-cli lint api/openapi.yaml --ruleset .spectral.yaml --fail-severity warn
       - run: oasdiff breaking /tmp/base.yaml api/openapi.yaml --fail-on ERR
   ```
10. **Derive, do not duplicate**: generate server interfaces/stubs and clients from the contract, run a mock server from it for consumer development, and add contract tests that validate real responses against the schema.
11. **Review** with at least one consumer representative before implementation starts; record decisions that deviate from conventions in the contract (`description`) or an ADR.

## Decision criteria

| Question | Option A | Option B | Choose A when | Choose B when |
|---|---|---|---|---|
| Contract format | OpenAPI (HTTP/JSON) | protobuf + gRPC | Browser, partner or public consumers; cacheable reads | Internal service-to-service, streaming, strict schema evolution via field numbers |
| Message interfaces | AsyncAPI | protobuf/Avro schema + registry | Documenting channels, bindings and both sides for humans | High-volume streams where a schema registry already enforces compatibility |
| Pagination | Cursor (opaque token over keyset) | Offset/limit | Large or frequently changing collections, infinite scroll, stable results under inserts | Small bounded collections, UI needs "jump to page N", total counts are cheap |
| Total count | Omit or make optional (`include=total`) | Always return | Count is expensive on large tables | Collection is small or count is indexed |
| Partial update | `PATCH` with JSON Merge Patch (RFC 7396) | `PATCH` with JSON Patch (RFC 6902) or field mask | Simple object updates; null means delete is acceptable | Array edits, explicit null values, or gRPC (field mask) |
| Long-running work | `202 Accepted` + status resource | Synchronous response | Work can exceed client/gateway timeouts | Bounded, fast operations |
| Error detail | RFC 9457 with typed `type` URIs | Ad-hoc `{error: "..."}` | Always for new APIs | Only to remain consistent inside a legacy API, with a migration note |
| Spec authoring | Hand-written spec is source of truth | Code-first generated spec | Multiple consumers, review before implementation | Single-consumer internal API, and generated spec is still linted and diffed |

Red flags in review, each needing a reason or a fix:

- Response schemas that mirror ORM models one-to-one (internal columns, foreign keys, audit flags exposed).
- Operations without documented error responses, or errors with different shapes per endpoint.
- List endpoints without a maximum page size or with unstable ordering.
- Booleans encoding state machines (`is_cancelled`, `is_refunded`) instead of a status enum.
- Free-form `object`/`additionalProperties: true` payloads on core resources.

Trade-off to state explicitly: contract-first adds up-front design and review time and requires generator discipline, in exchange for parallel consumer development, consistent surfaces and mechanically detected breaks.

## Safety requirements

- Do not publish, push or register a contract to a shared registry, developer portal or schema registry without human approval; publication is effectively irreversible for external consumers.
- Never weaken or disable a lint rule or breaking-change gate to make CI pass; a suppression needs a written justification and reviewer sign-off.
- Do not include real customer data, tokens, internal hostnames or secrets in `examples`; use synthetic values.
- Every operation must declare its security requirement; flag any operation that is unauthenticated and confirm it is intended.
- Problem Details bodies must not leak stack traces, SQL, or internal identifiers in `detail`.

## Verification

1. Lint passes with the committed ruleset: run the linter and paste the summary, e.g. `spectral lint openapi.yaml` or `buf lint` exits 0.
2. Breaking-change diff against the base branch shows no unapproved breaks: `oasdiff breaking` / `buf breaking` output attached.
3. The spec validates against its meta-schema (most linters do this; otherwise use a validator for the declared OpenAPI version).
4. Contract tests: real handler responses for each documented status code validate against the response schema (e.g. schema-validating middleware in tests, or a property-based tool such as Schemathesis run against a local instance).
5. Generated client compiles and a consumer can call the mock server for each use case from step 1.
6. Spot-check: every 4xx/5xx response uses `application/problem+json`; every list operation documents max page size and cursor semantics.

If a tool is not installed or CI cannot be run here, state which check is outstanding and provide the exact command; do not claim it passed.

## Expected output

1. Use-case list mapped to operations.
2. The contract file(s) (or a diff to existing ones) with schemas, errors, pagination and headers.
3. Lint ruleset additions and the CI job snippet for lint plus breaking-change detection.
4. Breaking-change assessment for any modification: each change classified as safe, breaking, or needs-versioning.
5. Generation/mock/contract-test plan.
6. Open decisions and items requiring human approval (publication, suppressions, unauthenticated operations).

## Failure conditions

Stop and ask instead of guessing when:

- Consumers and their upgrade constraints are unknown and the change is potentially breaking.
- The requested change is breaking and no versioning policy exists (hand off to `api-versioning-strategy`).
- The repo is code-first and generated spec output differs from the hand-written spec; ask which is the source of truth before editing either.
- Existing endpoints use a conflicting convention (different error shape or pagination) and it is unclear whether to stay consistent or migrate.
- A required field, enum or ID format depends on a domain rule nobody has confirmed.
