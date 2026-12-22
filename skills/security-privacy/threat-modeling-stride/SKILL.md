---
name: threat-modeling-stride
description: Run a scoped STRIDE threat model - data flow diagram, trust boundaries, threats per element, risk rating, mitigations mapped to concrete controls and tracked to closure. Use when designing or materially changing a system, feature or integration that handles sensitive data.
license: MIT
metadata:
  title: Threat Modeling with STRIDE
  version: "0.1.0"
  status: experimental
  tags: security, threat-modeling, stride, architecture, risk
  tested-with: claude-code
---

# Threat Modeling with STRIDE

## Purpose

A threat model is useful only if it is small enough to finish, specific enough that each threat names an element and an attacker action, and connected to work items that someone closes. This Skill produces a data flow diagram (DFD) with explicit trust boundaries, enumerates STRIDE threats per element, rates them consistently, maps each accepted mitigation to a control that can be verified, and leaves a worksheet that can be re-run when the design changes.

## When to use

- Design review of a new service, feature, integration, data pipeline or agent/tool integration.
- A change that moves a trust boundary: new external caller, new third-party processor, new admin path, new storage of sensitive data, new privilege.
- Pre-launch security review, or answering a customer or auditor request for a threat model.
- Revisiting an existing model after an incident or a significant architecture change.

Do not use for: line-by-line code review against a vulnerability list (use `owasp-api-security` for APIs, `web-application-security` for browser-facing apps), dependency risk (use `dependency-supply-chain-security`), or tenant isolation design details (use `multi-tenant-isolation`). This Skill identifies where those reviews are needed.

## Scope and boundaries

In scope: scoping, DFD, trust boundaries, STRIDE enumeration, likelihood/impact rating, mitigation design, control mapping, tracking and re-review triggers.
Out of scope: penetration testing, exploit development, compliance certification decisions, accepting risk on behalf of the business (the agent proposes; a named human owner accepts).

## Preconditions

Gather before drawing anything:

1. **Scope statement**: the feature or system, the version/commit or design doc it describes, and what is explicitly excluded. One model per reviewable unit; split if the DFD exceeds roughly one page.
2. **Assets**: data and capabilities worth attacking (credentials, personal data, payment data, money movement, admin functions, availability of a critical path). Classify sensitivity using the organisation's scheme if one exists.
3. **Actors**: legitimate user roles, operators, third parties, and attacker profiles that are realistic for this system (anonymous internet, authenticated low-privilege user, malicious tenant, compromised dependency, insider with read access).
4. **Architecture sources**: design docs, infrastructure as code, API specs, sequence diagrams, auth configuration. Read the code or config to confirm flows; do not model from memory.
5. **Existing controls and prior models**: what authentication, authorization, encryption, logging and rate limiting already exist, and earlier threat models to update rather than replace.

## Workflow

1. **Scope**: write the scope statement and assumptions (e.g. "cloud provider control plane is trusted", "TLS terminates at the load balancer"). Every assumption is a candidate threat if it turns out false; list them.
2. **Draw the DFD** with four element types: external entities, processes, data stores, data flows. Label each flow with protocol, authentication and data classification. Use Mermaid or plain text so it lives next to the code. Number elements (E1, P1, D1, F1) for reference.
3. **Mark trust boundaries** wherever the level of trust changes: internet to edge, edge to service, service to database, tenant to tenant, service to third party, user device to backend, CI to production. Flows crossing a boundary get the most attention.
4. **Enumerate STRIDE per element** using [references/stride-per-element.md](references/stride-per-element.md). For each applicable category write a threat as "attacker X does Y to element Z, causing W". Skip categories that do not apply, but record why if it is not obvious.
5. **Rate each threat** with the likelihood x impact grid below. Record the rationale in one line; ratings without rationale are not reviewable.
6. **Decide treatment**: mitigate, eliminate (remove the feature or data), transfer (contract, insurance, provider), or accept. Acceptance requires a named owner and an expiry or review date.
7. **Map mitigations to controls**: each mitigation names a concrete control (e.g. "mTLS between P2 and P3 enforced by service mesh policy", "per-object authorization check in `InvoiceService.get`") and how it will be verified (test, config check, scan, log query). Generic statements like "use encryption" are not mitigations.
8. **Fill the worksheet** [assets/stride-worksheet.md](assets/stride-worksheet.md) and create tracked work items (issue ids) for every open mitigation.
9. **Set re-review triggers**: new trust boundary, new data class, new external integration, auth change, or incident affecting a modelled element.
10. **Verify** as below and produce the output.

## Decision criteria

Risk rating grid (qualitative, consistent within one model):

| Likelihood \ Impact | Low (minor, contained) | Medium (one tenant/user group, recoverable) | High (many users, sensitive data, money, safety) |
|---|---|---|---|
| High (reachable by anonymous or any authenticated user, known technique) | Medium | High | Critical |
| Medium (needs specific privilege, insider, or chained weakness) | Low | Medium | High |
| Low (needs significant access or unlikely conditions) | Low | Low | Medium |

Treatment guidance:

| Rating | Default treatment | Who decides |
|---|---|---|
| Critical | Mitigate before release; block launch | Security owner + engineering lead |
| High | Mitigate before release or with a dated plan and compensating control | Engineering lead, security reviewed |
| Medium | Mitigate in planned work; may accept with owner and review date | Service owner |
| Low | Accept or fix opportunistically; record | Service owner |

Method choices:

| Situation | Prefer | Avoid |
|---|---|---|
| First model for a team | STRIDE per element on a small DFD | Exhaustive catalogue of every conceivable threat |
| Privacy-heavy feature | STRIDE plus a privacy pass (LINDDUN-style questions on linkability, identifiability, disclosure) | Treating privacy as only "information disclosure" |
| Vulnerability-level severity | CVSS for a specific found issue | CVSS for design-level threats with no concrete flaw |
| Large system | Several scoped models linked by shared boundaries | One diagram with fifty processes |

Trade-off to state explicitly: breadth versus finishability. A model that covers the boundary-crossing flows thoroughly is more valuable than one that lists every element shallowly and never gets reviewed.

## Safety requirements

- Do not probe, scan or exploit live systems to "confirm" a threat without explicit human approval of the target and method.
- Threat models describe weaknesses: store them where access is limited to the team and reviewers; do not paste them into public issues, tickets or chat.
- Do not include real secrets, customer data or internal hostnames beyond what the model requires; refer to secrets by name and location only.
- Risk acceptance is a human decision. The agent may recommend accept, but must record it as pending until a named owner confirms.

## Verification

Provide evidence, not assertions:

1. Every DFD element has at least one STRIDE row or a recorded reason for none; every boundary-crossing flow has Tampering and Information disclosure considered.
2. Each threat rated High or Critical has a mitigation with a named control, a verification method and a tracked work item id.
3. Claimed existing controls are confirmed in code or config with a file path or command output (e.g. the authorization middleware on the route, the TLS policy in the load balancer config, the bucket policy denying public access).
4. Where a mitigation is testable, a test exists or is filed: authorization tests for elevation threats, replay tests for spoofing, rate-limit tests for denial of service.
5. A second reviewer (human) has read the model; record their name or state that review is outstanding.

If architecture sources are missing or a control cannot be confirmed, mark the related rows "unverified" rather than assuming the control exists.

## Expected output

1. Scope statement, assumptions and exclusions.
2. DFD (Mermaid or text) with numbered elements and trust boundaries.
3. Completed worksheet: threats per element with STRIDE category, rating with rationale, treatment, control, verification, owner, work item.
4. Top risks summary (Critical and High) in priority order.
5. Accepted risks with owner and review date (pending confirmation if not yet confirmed).
6. Re-review triggers and the date or event of the next review.

## Failure conditions

Stop and ask instead of guessing when:

- The scope cannot be bounded (no design doc, no code, conflicting descriptions of the architecture).
- Asset sensitivity or data classification is unknown and changes the rating.
- A Critical threat has no feasible mitigation within the planned release and nobody with authority to accept risk is identified.
- The request is to threat model a system the requester does not own or operate (third-party product without authorization).
