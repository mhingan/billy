# OWASP API Security Top 10 (2023) - review guide

Primary source: OWASP API Security Project, 2023 edition, https://owasp.org/API-Security/editions/2023/en/0x11-t10/ . The summaries below are written in our own words for review use; read the official entries for the authoritative descriptions, examples and references.

Search patterns use `rg` and are starting points: frameworks differ, and a match is a place to read, not a finding. Replace paths and globs to fit the repository.

---

## API1:2023 Broken Object Level Authorization (BOLA)

What it is: an endpoint takes an object identifier from the caller and acts on that object without confirming the caller may access it.

Search:
- Lookups by id from the request: `rg -n "(get|find|filter|load|fetch)\w*\(.*(params|query|path|args|kwargs|request)\b.*id"`
- ORM primary key access: `rg -n "\.get\(\s*(pk|id)=|findById\(|find_by_id\(|objects\.get\("`
- GraphQL resolvers and gRPC handlers that take an `id` argument.
Read each match and confirm an ownership predicate or policy call that uses the authenticated principal.

Test: user A creates object, user B requests, updates and deletes it by id; repeat for nested routes and bulk endpoints. Expect 404 (or the project's convention) and no data.

Fix: scope the query by the principal (`WHERE id = $1 AND owner_id = $2`), or call a central authorization function with (principal, action, object) on every path. Prefer one enforcement point that new endpoints cannot forget, plus tests generated from the route list.

## API2:2023 Broken Authentication

What it is: weaknesses in how callers prove identity or how tokens are issued and validated, letting attackers assume other identities.

Search:
- JWT handling: `rg -n "jwt\.(decode|verify)|jsonwebtoken|PyJWT|jose"` and check for disabled verification, `none` algorithm acceptance, algorithm taken from the token header, missing `aud`/`iss`/`exp` checks.
- Hand-rolled token or password logic: `rg -n "md5|sha1\(|hashlib\.sha256\(.*password|==\s*token"`
- Login, reset and OTP endpoints without throttling.

Test: expired, tampered, wrong-audience and unsigned tokens are rejected; credential stuffing against login is throttled; reset tokens are single-use and expire; API keys are not accepted in URLs where they would be logged.

Fix: use maintained libraries with explicit algorithm allowlists and claim validation; constant-time comparisons; password hashing with a memory-hard or adaptive function; throttling and anomaly signals on authentication endpoints.

## API3:2023 Broken Object Property Level Authorization (BOPLA)

What it is: the caller may access the object but not every property of it. Covers both excessive data exposure (reading fields they should not see) and mass assignment (writing fields they should not set).

Search:
- Binding whole request bodies to models: `rg -n "\*\*request\.(json|data)|Object\.assign\(.*req\.body|\.update\(req\.body|fields\s*=\s*['\"]__all__"`
- Returning ORM entities or full records directly: `rg -n "return\s+(jsonify|Response)\(.*\.__dict__|res\.json\(\s*\w+\s*\)"`
- Sensitive fields in response schemas: `rg -n "password|secret|token|ssn|is_admin|role|internal" --glob '*openapi*'`

Test: send `role`, `is_admin`, `owner_id`, `tenant_id`, `price`, `status` in create/update requests and assert they are unchanged; compare response fields per role against the intended contract.

Fix: explicit input DTO/schema per operation and role with an allowlist of writable fields; explicit output schemas; never serialise persistence models directly.

## API4:2023 Unrestricted Resource Consumption

What it is: requests can consume CPU, memory, storage, bandwidth or paid third-party services without limits, causing outages or cost.

Search:
- Pagination: `rg -n "limit|page_size|per_page|first:"` and check for a server-side maximum.
- Upload and body limits, GraphQL depth/complexity plugins, batch endpoints, regexes on user input.
- Outbound calls without timeouts: `rg -nP "requests\.(get|post)\((?![^)]*timeout)|fetch\(|http\.Client\{"` (`-P` enables the lookahead)
- Cost-bearing calls: SMS, email, LLM, payment, geocoding providers.

Test: oversize page, body, file, array and query depth are rejected; repeated cost-bearing calls hit a per-identity cap.

Fix: hard maxima in code and gateway, timeouts on every outbound call, per-identity rate limits and quotas, spend limits configured at providers, async processing with bounded queues for heavy work.

## API5:2023 Broken Function Level Authorization (BFLA)

What it is: a caller can invoke a function (often administrative or privileged) that their role should not reach, because the check is missing or enforced only in the client.

Search:
- Admin and internal routes: `rg -n "/admin|/internal|/manage|/debug|isAdmin|is_staff|role =="`
- Routes lacking the authorization decorator or middleware used elsewhere; compare route list with decorator usage.
- HTTP method gaps: a `GET` is protected but `PUT`/`DELETE` on the same path is not.

Test: for every privileged function, call it as a low-privilege and as an unauthenticated user; vary HTTP methods on each path.

Fix: deny by default at the router; declare required permission per handler; one policy layer; tests derived from the route list asserting each route's permission.

## API6:2023 Unrestricted Access to Sensitive Business Flows

What it is: a legitimate business flow is harmful when automated at scale, such as buying limited stock, mass account creation, referral abuse or reservation hoarding. No individual request is technically invalid.

Search: identify flows from product knowledge and routes (checkout, signup, invite, coupon, booking, voting, comment posting). Code search alone rarely finds this risk.

Test: script the flow at volume from one and from many identities in a test environment; check what stops it.

Fix: flow-specific controls chosen with the product owner: per-account and per-payment-instrument limits, device or behaviour signals, step-up verification, queueing or lotteries for scarce items, delayed fulfilment with review.

## API7:2023 Server Side Request Forgery (SSRF)

What it is: the API fetches a URL or resource location supplied or influenced by the caller, letting the attacker reach internal services or cloud metadata from the server's network position.

Search: `rg -n "requests\.(get|post)\(|urlopen\(|axios\.(get|post)\(|fetch\(|http\.Get\(|HttpClient"` and trace whether the URL derives from input (webhook targets, import-from-URL, image previews, PDF renderers, XML external entities).

Test: with a local canary listener, submit URLs that resolve to loopback, link-local (`169.254.169.254`), private ranges, IPv6 equivalents, decimal/octal IP encodings, and an allowed host that redirects to an internal one.

Fix: allowlist destinations where possible; otherwise resolve DNS, reject private/reserved ranges, connect to the resolved address (to prevent DNS rebinding), disable or re-validate redirects, route through an egress proxy, and require IMDSv2 or equivalent metadata protections in the cloud.

## API8:2023 Security Misconfiguration

What it is: insecure defaults or settings anywhere in the API stack: verbose errors, debug features, missing TLS, permissive CORS, unnecessary HTTP methods, missing security headers on API responses, outdated components.

Search: `rg -n "DEBUG\s*=\s*True|debug:\s*true|app\.debug|stack|traceback|Access-Control-Allow-Origin|allow_origins|verify\s*=\s*False|InsecureSkipVerify"`

Test: trigger errors and confirm no stack traces or internal details; send cross-origin requests with credentials from an unlisted origin; check TLS configuration; check `OPTIONS` and unused methods.

Fix: environment-specific hardened configuration, generic error responses with correlation ids, CORS allowlists (never reflect arbitrary origins with credentials), configuration checks in CI.

## API9:2023 Improper Inventory Management

What it is: the organisation does not know all API hosts, versions and endpoints that are exposed, so old versions, beta environments and undocumented routes stay reachable with weaker controls.

Search: compare the generated route list with the published OpenAPI document; look for multiple version prefixes, feature-flagged routes, and environment hostnames in config.

Test: request older versions and undocumented routes found in code; check non-production hosts for production data or weaker auth.

Fix: generated inventory with owner and lifecycle state per endpoint, gateway configured to expose only inventoried routes, deprecation and retirement dates, the same controls on every environment reachable from outside.

## API10:2023 Unsafe Consumption of APIs

What it is: the service trusts data from third-party or partner APIs more than user input, so a compromised or malicious upstream can inject data, redirect requests or exhaust resources.

Search: clients for external APIs; check TLS verification, timeouts, response size limits, schema validation, and whether redirects are followed blindly.

Test: point the client at a stub returning malformed, oversized, slow and redirecting responses, and payloads containing injection strings; confirm safe handling.

Fix: validate upstream responses against a schema, bound time and size, verify TLS, do not follow redirects to unexpected hosts, escape or parameterise upstream data before using it in queries, commands or templates.
