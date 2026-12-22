# STRIDE per element

STRIDE was introduced at Microsoft; the per-element applicability below follows the commonly taught mapping. Background reading: Adam Shostack, "Threat Modeling: Designing for Security" (Wiley, 2014), and the OWASP threat modeling resources (https://owasp.org/www-community/Threat_Modeling).

## Categories, the property each violates, and typical controls

| Category | Property violated | Typical controls |
|---|---|---|
| Spoofing | Authentication | Strong authentication, mTLS/workload identity, signed requests, anti-replay nonces, phishing-resistant MFA |
| Tampering | Integrity | Authorization on writes, input validation, TLS, signatures/MACs, immutable storage, checksums |
| Repudiation | Non-repudiation / accountability | Audit logs with actor, action, target, time; tamper-evident log storage; signed approvals |
| Information disclosure | Confidentiality | Authorization on reads, encryption in transit and at rest, minimisation, redaction in logs and errors |
| Denial of service | Availability | Rate limits, quotas, timeouts, bounded queues, autoscaling limits, isolation of noisy workloads |
| Elevation of privilege | Authorization | Least privilege, per-object and per-function authorization, sandboxing, separation of admin paths |

## Applicability

| Element | S | T | R | I | D | E |
|---|---|---|---|---|---|---|
| External entity (user, third party) | yes |  | yes |  |  |  |
| Process (service, function, job) | yes | yes | yes | yes | yes | yes |
| Data store (DB, bucket, cache, log) |  | yes | yes (if it is a log) | yes | yes |  |
| Data flow (request, message, file transfer) |  | yes |  | yes | yes |  |

## Prompt questions per category

Spoofing
- How does this element prove who it is to the next one? Can a token, API key or session be replayed or stolen from logs, URLs or browser storage?
- Can a caller choose an identifier (user id, tenant id, service name) that the receiver trusts without checking?

Tampering
- Who can write to this store or flow, including operators and CI? Is anything deserialised from untrusted input?
- Can a message be modified between producer and consumer (queue without authentication, unsigned webhooks)?

Repudiation
- If this action is disputed, which log proves who did it? Can the actor delete or alter that log?
- Are admin and support actions logged with the real operator identity, not a shared account?

Information disclosure
- What leaves this element in responses, errors, logs, metrics, traces, analytics, backups and caches?
- Is data returned beyond what the caller needs (whole objects, internal fields)?

Denial of service
- What is the most expensive request an unauthenticated or low-privilege caller can make? Is there a bound on size, count, depth, and time?
- Does a slow dependency exhaust threads, connections or queue capacity?

Elevation of privilege
- Is authorization checked per object and per function, server-side, on every path including batch and GraphQL resolvers?
- Can this process reach credentials or networks beyond its job (metadata endpoints, shared service accounts)?

## Writing a good threat row

Weak: "Attacker steals data."
Strong: "Authenticated user of tenant A calls `GET /exports/{id}` (P2) with an export id from tenant B; P2 checks authentication but not export ownership, disclosing B's export file from D3."
