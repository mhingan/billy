---
name: owasp-api-security
description: Review and test an HTTP, GraphQL or RPC API against the OWASP API Security Top 10 2023 - object and property level authorization, authentication, resource limits, SSRF, inventory and unsafe upstream consumption. Use when reviewing or hardening API code or specs.
license: MIT
metadata:
  title: OWASP API Security Review
  version: "0.1.0"
  status: experimental
  tags: security, api, owasp, authorization, appsec
  tested-with: claude-code
---

# OWASP API Security Review

## Purpose

API vulnerabilities are dominated by authorization logic that is correct on most routes and missing on one, by responses that return more fields than the caller may see, and by endpoints nobody remembers exist. Scanners find few of these because they need knowledge of who owns what. This Skill walks an API against the OWASP API Security Top 10 (2023 edition) with, for each risk, what to search for in code, how to test it with two identities, and the fix pattern, and reports findings with evidence.

## When to use

- Security review of a REST, GraphQL, gRPC or WebSocket API, its OpenAPI/GraphQL schema, or a pull request that adds or changes endpoints.
- Hardening before exposing an internal API to partners, mobile clients or the internet.
- Writing authorization and abuse test suites for an API.
- Triage of an API-related bug bounty or pentest report.

Do not use for: browser-facing concerns such as XSS, CSRF, clickjacking, cookie flags and content security policy (use `web-application-security`; this Skill covers the API surface regardless of client), designing the authorization model itself (use `authorization-policy-design`), login and token flow design (use `authentication-flow-design`), design-level threat enumeration (use `threat-modeling-stride`), or tenant isolation architecture (use `multi-tenant-isolation`).

## Scope and boundaries

In scope: the ten 2023 risk categories applied to the API's code, configuration, schema and deployed inventory; two-identity authorization tests; fix patterns; finding write-ups.
Out of scope: active testing of systems not owned by the requester, denial-of-service load tests against shared environments, network-layer controls beyond what the API configures. The Top 10 is an awareness list, not a complete standard; for verification depth reference OWASP ASVS.

## Preconditions

Inspect before reviewing:

1. **Inventory**: route table or schema. Generate it from the framework (router dump, OpenAPI document, GraphQL introspection in a dev environment) rather than reading files by hand. Include versions (`/v1`, `/v2`), internal and admin routes.
2. **Identity model**: how callers authenticate (sessions, OAuth2/OIDC access tokens, API keys, mTLS) and which claims carry user, tenant and role.
3. **Authorization layer**: where checks live (middleware, decorators, policy engine, service layer, database RLS). Note whether checks are per route, per object, or both.
4. **Data model**: which objects are owned by whom; which fields are sensitive or server-controlled (`role`, `is_admin`, `price`, `tenant_id`, `owner_id`, `status`).
5. **Outbound calls**: code that fetches user-supplied URLs (webhooks, imports, previews) and every third-party API the service consumes.
6. **Gateway and runtime config**: rate limits, body size limits, timeouts, CORS, TLS, error handling, debug flags, per environment.

## Workflow

1. **Build the endpoint matrix**: method, path, auth required, roles allowed, object owner, sensitive fields in request and response. This is the backbone of the review and of the tests.
2. **Walk the ten risks** using [references/owasp-api-top10-2023.md](references/owasp-api-top10-2023.md). For each: run the searches, read the matched code, and note candidate findings with file:line.
3. **Prioritise API1, API3 and API5** (object, property and function level authorization). Trace each handler from the route to the data access call and confirm an ownership or permission check that uses the authenticated principal, not an id from the request.
4. **Test with two identities** in a local or dedicated test environment: user A and user B (and tenant A/B if multi-tenant), plus a low-privilege and an admin role. For each object endpoint, A attempts B's ids; for each admin function, the low-privilege role attempts it; for each write, extra fields such as `role` or `owner_id` are sent.
5. **Check resource consumption**: pagination caps, body and upload limits, GraphQL depth/complexity limits and batching, timeouts on outbound calls, per-identity rate limits, and cost-bearing operations (SMS, email, paid third-party calls).
6. **Check business flows** (API6): identify flows that are harmful when automated at scale (account creation, checkout of limited stock, referral credits, password reset) and whether there is a control beyond plain rate limiting.
7. **Check SSRF and upstream consumption** (API7, API10): URL fetchers use an allowlist and block internal ranges after DNS resolution and on every redirect; responses from third-party APIs are validated, size-bounded and time-bounded like user input.
8. **Check configuration and inventory** (API8, API9): debug endpoints, verbose errors, permissive CORS with credentials, missing TLS, outdated API versions still routed, undocumented endpoints, non-production environments with production data.
9. **Write findings** with risk id, location, reproduction, impact, fix, and test. Add regression tests for every confirmed authorization finding.
10. **Verify** as below and produce the output.

## Decision criteria

| Risk | Where it usually hides | Preferred fix pattern |
|---|---|---|
| API1 BOLA | `get_by_id(request.params.id)` with no owner predicate | Query scoped by principal (`WHERE id = $1 AND owner_id = $2`) or central policy check per object; 404 for non-owned |
| API2 Broken authentication | Custom token parsing, unverified JWT algorithms, unthrottled login/reset | Vetted library, fixed algorithm and audience/issuer checks, throttling and lockout signals |
| API3 BOPLA | `Model(**request.json)`, `serializer(fields='__all__')`, returning ORM objects | Explicit input and output schemas per role; server-controlled fields never bound from input |
| API4 Resource consumption | Unbounded `limit`, uploads, GraphQL queries, outbound fan-out | Hard caps, timeouts, quotas, cost limits per identity |
| API5 BFLA | Admin routes protected only by being undocumented or by client UI | Deny by default; role/permission check per function, enforced server-side |
| API6 Sensitive business flows | Purchase, signup, referral, voting endpoints | Flow-specific controls: device or behaviour signals, step-up, per-account limits, human review |
| API7 SSRF | `requests.get(user_url)`, image proxies, webhook targets | Allowlist, resolve-then-check against private and metadata ranges, no redirects or re-check each, egress proxy |
| API8 Misconfiguration | Debug mode, stack traces, `Access-Control-Allow-Origin` reflecting origin with credentials | Hardened config per environment, checked in CI |
| API9 Inventory | Old versions, beta hosts, forgotten internal routes | Generated inventory, owners, retirement dates, gateway blocks unlisted routes |
| API10 Unsafe consumption | Trusting partner API responses, following their redirects, no timeouts | Validate schema, bound size and time, TLS verification, treat as untrusted input |

API style specifics:

| Style | Extra checks |
|---|---|
| GraphQL | Authorization in every resolver and on nested fields, not only on the root query; depth, complexity and alias/batch limits; introspection disabled or restricted outside development; field suggestions in errors |
| gRPC | Per-method authorization in interceptors; reflection service disabled in production; message size limits; deadlines enforced server-side |
| WebSocket / streaming | Authentication at upgrade and re-checked for long-lived connections; per-message authorization on subscribed topics; origin check on upgrade |
| Webhooks received | Signature verification with constant-time comparison, timestamp tolerance against replay, idempotent processing |
| Batch / bulk endpoints | Authorization per item, not per request; partial-failure reporting that does not leak which foreign ids exist |

Severity guidance: an authorization bypass that exposes or modifies other users' data is High or Critical regardless of how hard ids are to guess; UUIDs reduce enumeration but are not an access control.

## Safety requirements

- Run two-identity and abuse tests only against local, CI or dedicated test environments with synthetic accounts. Testing production or third-party systems requires explicit written authorization from the human, including scope and time window.
- Never run load or resource-exhaustion tests against shared environments without approval.
- Do not exfiltrate or print real user data found during testing; record the field names and counts as evidence.
- SSRF testing must not target real cloud metadata endpoints or internal hosts in shared environments; use a local canary listener.
- Treat confirmed findings as confidential: report to the human, not in public issues.

## Verification

Provide evidence, not assertions:

1. Endpoint matrix generated from the running router or schema, with a count that matches the framework's route listing.
2. Two-identity tests in the test suite: for every object endpoint, a test where user A requests user B's object and asserts 404 (or 403 per project convention) and no data in the body. Show the test command and its result.
3. Mass assignment tests: write requests containing server-controlled fields leave them unchanged (assert in the database).
4. Limits: requests exceeding page size, body size and GraphQL depth are rejected; show the configured values and a test or curl against a local instance.
5. SSRF: a test that a URL resolving to `127.0.0.1`, `169.254.169.254` or a private range is rejected, including via a redirect.
6. Each finding has a reproduction that was actually run, or is labelled "code review only, not reproduced".

If a test environment is unavailable, deliver the code-level findings and the test cases as files, and state that they were not executed.

## Expected output

1. Scope and endpoint matrix (or path to it).
2. Findings table: id, OWASP risk (e.g. API1:2023), location (file:line or route), severity, evidence, reproduction status, fix.
3. Fix patches or precise fix descriptions per finding.
4. Regression tests added (paths) and their run result.
5. Risks reviewed with no findings, with what was checked, so absence is auditable.
6. Items needing human decision (risk acceptance, production testing authorization, business-flow controls).

## Failure conditions

Stop and ask instead of guessing when:

- The ownership rule for an object type is not discoverable in code or documentation.
- The only available environment for dynamic testing is production or contains real customer data.
- Authorization is enforced in a component outside the repository (gateway, service mesh, policy service) whose configuration is not available.
- The requester asks to test an API they do not own or operate.
