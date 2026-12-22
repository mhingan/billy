---
name: contract-testing
description: Design and review contract tests between services - consumer-driven contracts (Pact as the example), provider schema checks, broker and can-i-deploy gating, provider states and async message contracts. Use when two independently deployed services or a producer and consumer must not break each other.
license: MIT
metadata:
  title: Contract Testing
  version: "0.1.0"
  status: experimental
  tags: testing, contract-testing, pact, microservices, api, messaging
  tested-with: claude-code
---

# Contract Testing

## Purpose

When services deploy independently, the most common integration failure is not broken logic but a mismatch: a renamed field, a status code that changed, an enum value the consumer never handled, a message published with a new shape. End-to-end environments catch these late, slowly and flakily. Contract tests catch them at build time by checking each side in isolation against a shared, versioned description of exactly what the consumer relies on, and gate deployment on whether the versions about to coexist are compatible.

## When to use

- Two or more services (or a backend and a mobile/web client) owned by different teams or deployed on different schedules.
- Replacing a slow or flaky shared e2e environment that exists mainly to catch integration breakage.
- Introducing or reviewing Pact (or a similar tool), a contract broker, or a `can-i-deploy` gate in CI.
- Event-driven systems where producers and consumers of Kafka, SNS/SQS, RabbitMQ or similar topics evolve separately.

Do not use for: choosing which risks need tests at all (`risk-based-test-design`), user-journey e2e testing (`critical-user-journey-testing`), API versioning policy (`api-versioning-strategy`), or broader release orchestration (`release-strategy-design`).

## Scope and boundaries

In scope: choosing consumer-driven versus provider-driven contracts, writing consumer tests and provider verification, provider states, broker workflow and deployment gating, message contracts, and what contract tests must not try to do.
Out of scope: functional correctness of the provider's business logic (that is the provider's own unit and integration tests), performance, authentication flows end to end, and operating a broker in production without the owners' approval.

## Preconditions

Inspect first:

1. **Who consumes what.** List every consumer of the provider API or topic, including clients outside the repository. Consumer-driven contracts only protect consumers that publish contracts.
2. **Ownership and cadence.** Same team and same deploy (contracts add little) or separate teams and pipelines (contracts pay off).
3. **Interface style.** HTTP/JSON, gRPC/protobuf, GraphQL, or messages. Protobuf and Avro already have schema compatibility tooling that may cover much of the need.
4. **Existing specs.** OpenAPI, AsyncAPI, `.proto`, Avro schemas with a registry; whether they are generated from code or hand-maintained, and whether they are verified against the implementation.
5. **Deployment tracking.** Whether CI knows which version of each service is in each environment. `can-i-deploy` style gating needs this.
6. **Tool and versions in use.** Pact library and specification version (V2, V3, V4 differ in matcher and message support), broker (self-hosted Pact Broker or a hosted service). Check the project's lockfile rather than assuming.

## Workflow

1. **Pick the contract style** per interface using Decision criteria. Mixed is normal: consumer-driven for internal HTTP, schema registry compatibility for Avro topics.
2. **Write consumer tests against a mock provider.** The consumer test exercises the consumer's real client code (the HTTP adapter, deserializer, mapping) against a mock started by the tool; the interactions it records become the contract. Specify only what the consumer actually reads.
3. **Use matchers, not literals,** for values that legitimately vary: type matchers, regex for formats, "each like" for arrays. Literal values only where the consumer branches on them (status enums, error codes). Over-specified contracts break on harmless provider changes and teach teams to ignore failures.
4. **Name provider states** for each interaction as business preconditions ("order 42 exists and is shipped", "user has no payment methods"), not as SQL or fixture file names. Parameterise states rather than hard-coding ids where the tool supports it.
5. **Publish the contract to the broker** from consumer CI, tagged with the consumer version (git SHA) and branch. Never publish from a developer laptop to the shared broker.
6. **Verify on the provider side** by replaying interactions against the real provider running in-process or locally, with downstream dependencies stubbed. Implement provider state handlers that set up data through the provider's own repositories or test fixtures. Select which contracts to verify with consumer version selectors (for example the main branch and the versions currently deployed or released), and publish verification results back to the broker with the provider version.
7. **Gate deployments.** Before deploying any participant to an environment, run `can-i-deploy` for that version against that environment; after a successful deploy, record the deployment so the broker knows what is live. Without recording deployments, the gate checks against the wrong versions.
8. **Handle new contracts without blocking providers:** enable pending pacts so a newly published consumer expectation does not fail the provider build until it has been verified once; optionally include work-in-progress pacts from feature branches. A webhook from the broker can trigger provider verification when a changed contract is published.
9. **Message contracts.** For async interfaces the consumer test feeds a sample message to the real message handler (no broker, no network) and the contract records the expected message; provider verification calls the code that builds the message and compares. See [references/message-contracts.md](references/message-contracts.md).
10. **Review the scope of each interaction** against the boundaries below and delete interactions that are really functional tests.

Minimal consumer test with Pact JS (V3 API; check the installed `@pact-foundation/pact` version):

```ts
import { PactV3, MatchersV3 } from "@pact-foundation/pact";
const { integer, string } = MatchersV3;

const provider = new PactV3({ consumer: "checkout-web", provider: "orders-api" });

it("reads a shipped order", () => {
  provider
    .given("order 42 exists and is shipped")
    .uponReceiving("a request for order 42")
    .withRequest({ method: "GET", path: "/orders/42" })
    .willRespondWith({ status: 200, body: { id: integer(42), status: string("shipped") } });
  return provider.executeTest(async (mock) => {
    const order = await new OrdersClient(mock.url).getOrder(42); // real client code
    expect(order.status).toBe("shipped");
  });
});
```

## Decision criteria

| Situation | Prefer | Why |
|---|---|---|
| Internal HTTP API, few known consumers, separate teams | Consumer-driven contracts (Pact) | Provider learns exactly which fields are used; unused fields can be removed safely |
| Public or partner API, many unknown consumers | Provider schema (OpenAPI) verified against the implementation plus breaking-change diff in CI | Consumers cannot be enumerated; spec is the contract |
| Provider already publishes an OpenAPI spec and consumers will not write Pact tests | Bi-directional or schema-based comparison of consumer mocks against the spec (offered by some hosted brokers; check licensing) | Lower adoption cost; weaker guarantee because the spec may not match runtime behaviour |
| Avro or protobuf topics with a schema registry | Registry compatibility mode (backward/forward/full) enforced in CI | Tooling already exists; add consumer-driven message contracts only for semantic expectations |
| Same team, same repo, deployed together | Ordinary integration tests | Contracts add ceremony without independent-deploy benefit |
| GraphQL | Schema checks against registered operations from clients | Field-level usage is the contract |

What contract tests must not do:

| Do not | Instead |
|---|---|
| Assert business outcomes ("discount applied is 10%") | Provider unit tests |
| Chain interactions into a user journey | A small number of e2e journey tests |
| Hit real downstream services during provider verification | Stub the provider's own dependencies |
| Encode every field the provider returns | Only fields the consumer reads |
| Use provider states that require a shared, long-lived database | Per-verification setup via the provider's code |
| Replace authentication testing | Contract the presence and format of auth headers; test auth elsewhere |

## Safety requirements

- Do not deploy to, or record deployments for, shared or production environments in the broker without explicit approval; `record-deployment` changes what every other team's gate checks against.
- Never commit broker tokens or provider credentials to the repository or print them; use CI secrets with the narrowest scope (a read-only token for verification-only jobs where the broker supports it).
- Do not disable `can-i-deploy` or force a deploy past a failed verification to unblock a release; escalate to both owning teams.
- Contracts and provider-state fixtures must not contain real customer data; use synthetic values.
- Do not delete or overwrite published contracts or verification results in a shared broker without the owning team's consent.

## Verification

1. **Consumer side:** run the consumer contract tests; confirm the generated contract file contains only fields the client code reads (inspect the JSON) and uses matchers for variable values.
2. **Provider side:** run verification locally against the published or local contract; then break it deliberately (rename a response field used by the consumer) and confirm verification fails with a clear diff. Revert.
3. **Gate:** run `can-i-deploy` (or the tool's equivalent) for the current versions and environment and show its output; confirm it returns non-zero for a version pair known to be incompatible.
4. **Message contracts:** confirm the consumer test invokes the real handler and the provider test invokes the real message builder, not a hand-written copy of the payload.
5. **Spec-based checks:** run the breaking-change diff between the base and head spec and confirm it fails on a removed required field.

If no broker or provider environment is available, verify against a local contract file and state that gating was not exercised.

## Expected output

1. Contract style chosen per interface, with the reason.
2. Consumer test code and the resulting contract (or a description of its interactions), with matchers called out.
3. Provider verification setup: how the provider is started, state handlers, consumer version selectors, result publishing.
4. CI workflow: publish, verify, `can-i-deploy`, record deployment, and where pending/WIP pacts apply. See [references/broker-workflow.md](references/broker-workflow.md).
5. List of interactions removed or rejected as functional tests.
6. Verification evidence gathered and checks not run.

## Failure conditions

Stop and ask instead of guessing when:

- Consumers of the provider are unknown or external and cannot be asked to publish contracts.
- The CI system has no record of which version runs in which environment, and gating is requested.
- Provider states require data or systems the provider team does not control.
- A verification failure reflects a genuine breaking change already deployed; the fix is a coordination decision between teams, not a test edit.
- The requested "contract tests" are really full workflow tests across several services.
