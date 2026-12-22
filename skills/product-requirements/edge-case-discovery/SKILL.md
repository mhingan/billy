---
name: edge-case-discovery
description: Systematically find edge cases in a feature, spec or code path using heuristics for boundaries, empty and null, unicode, time zones and DST, concurrency, retries, partial failure, permissions, scale, locale and money rounding. Use when hardening a design or test plan.
license: MIT
metadata:
  title: Edge Case Discovery
  version: "0.1.0"
  status: experimental
  tags: edge-cases, testing, requirements, robustness, risk
  tested-with: claude-code
---

# Edge Case Discovery

## Purpose

Edge cases are found by method, not by inspiration. Ad hoc brainstorming finds the cases the author already thought of; a structured sweep over the inputs, state, time, environment and actors of a feature finds the ones that cause incidents: the refund that rounds to a different cent than the charge, the report that drops the DST hour, the retry that sends two emails, the name with a combining character that breaks uniqueness.

This Skill applies a fixed heuristic catalogue ([references/edge-case-heuristics.md](references/edge-case-heuristics.md)) to a concrete feature, prunes the irrelevant cases, ranks what remains by likelihood and impact, and states for each case the expected behaviour (or the question that must be answered to define it).

## When to use

- A spec or story is about to be built and nobody has asked "what happens when ..." beyond the happy path.
- A test plan or PR seems to cover only valid inputs and one error.
- An incident or bug suggests a whole class of cases was missed and the neighbouring cases need a sweep.
- Code handles money, time, identity, text from users, external calls, or concurrent writers.

Do not use for:

- Writing the final Given/When/Then criteria for the cases found (`acceptance-criteria-design`).
- Building the requirement list itself (`requirements-to-spec`).
- Threat modelling or attack-surface review (`web-application-security`); this Skill covers permission edge cases but not adversarial security analysis.
- Fault injection in running systems (`chaos-and-fault-injection`) or load testing (`load-stress-capacity-testing`).

## Scope and boundaries

In scope: enumerating edge cases for a named feature or code path, deciding expected behaviour or raising questions, ranking, and mapping cases to tests or criteria. Reading code to find unhandled branches.

Out of scope: fixing the code, running tests against shared environments, generating large fuzz corpora. If code inspection shows a defect, report it with location and a minimal reproduction; fix only if the user asks.

## Preconditions

1. **The unit of analysis.** One feature, endpoint, job, or function. If the request is "the whole app", ask for the riskiest flow or pick one and say so.
2. **Inputs and their types**: request fields, file uploads, query params, events consumed, config values, clock, and data read from storage.
3. **State and lifecycle**: what entities change, which states they pass through, and which transitions are allowed.
4. **External dependencies**: databases, queues, third-party APIs, caches, and their timeout/retry settings in code (`rg -n "timeout|retry|backoff"`).
5. **Concurrency model**: how many workers, pods or tabs can act on the same entity; transaction isolation level; idempotency keys.
6. **Existing coverage**: tests and validation for the area, so known cases are not re-reported as findings.

## Workflow

1. **Draw the feature as a pipeline**: actor -> input -> validation -> state change -> side effects (emails, payments, events) -> output. Edge cases cluster at each arrow.
2. **Sweep the catalogue** in [references/edge-case-heuristics.md](references/edge-case-heuristics.md) category by category. For each heuristic, ask whether the feature has the relevant ingredient (a number, a string, a timestamp, a list, a second actor, a remote call). Skip categories with no ingredient and record that you skipped them.
3. **Instantiate concretely.** "Boundary on quantity" becomes "quantity 0, 1, max-per-order 99, 100, negative, non-integer 1.5". Abstract cases are not useful to testers.
4. **Read the code where it exists.** For each instantiated case, find the line that handles it: validator, guard clause, constraint, `try/except`. No handler is a finding; a handler with untested behaviour is a lower-severity finding.
5. **Decide expected behaviour.** For each case, write the behaviour the system should exhibit (reject with a specific error, clamp, queue, accept and normalise). If the spec does not say and the choice matters, raise a question instead of choosing.
6. **Rank** with the Decision criteria table: likelihood x impact, adjusted for detectability.
7. **Prune** cases that are impossible given upstream guarantees, but only when the guarantee is verified (a DB constraint, a typed schema, a validated gateway), not assumed.
8. **Map** each kept case to a home: acceptance criterion, unit/property test, integration test, monitoring alert, or "accepted risk" with an owner.

## Decision criteria

Ranking:

| Impact \ Likelihood | Routine (happens in normal use) | Plausible (some users, some days) | Rare (needs unusual timing or data) |
|---|---|---|---|
| Money, data loss, security, legal | Must handle before release | Must handle before release | Handle or explicit sign-off |
| Wrong data visible to users | Must handle | Handle | Test or monitor |
| Degraded UX, recoverable | Handle | Test or backlog | Backlog or accept |

Raise detectability: a silent wrong result ranks higher than a loud failure of the same impact.

Choosing where a case lives:

| Case type | Best home |
|---|---|
| Input domain (format, range, length) | Validation rule + unit or property-based test |
| Time and calendar | Unit tests with an injected clock and fixed zones |
| Concurrency, retries, idempotency | Integration test with two actors or a replayed request; DB constraint as the real guard |
| Partial failure across systems | Design change (outbox, compensation) + integration test; acceptance criterion for user-visible outcome |
| Scale (large lists, big files) | Limit in spec + test at the limit; load testing for throughput |
| Permissions | Criterion per forbidden actor + API-level test |

Prefer a structural guard (constraint, type, idempotency key) over a test alone for anything in the top row.

## Safety requirements

- Do not probe edge cases against production or shared environments (sending malformed requests, triggering retries, creating concurrent writes) without explicit approval and a named target.
- Use synthetic data; do not copy real user names, addresses or payment details to illustrate unicode or locale cases.
- Report suspected security issues (authorisation bypass, injection) privately to the user rather than in public issue text, and recommend `web-application-security` for a full review.

## Verification

1. **Catalogue coverage**: list each category in the heuristics reference with either at least one instantiated case or a one-line reason it does not apply.
2. **Code evidence**: for each "handled" claim, cite the file and line of the guard; for each "unhandled" claim, cite where the case flows through without a guard. If code is not available, mark all cases as "behaviour unverified".
3. **Reproduction**: for top-row findings, provide a minimal input or test that demonstrates current behaviour, run it locally if possible (`pytest path::test -q`), and report the actual result. If it cannot be run, say why.
4. **Questions closed**: each open question names the decision owner and the cases it blocks.

## Expected output

1. Unit of analysis and pipeline sketch.
2. Edge-case table: ID, category, concrete case, current behaviour (with evidence), expected behaviour or question, rank, home (test/criterion/guard/accepted risk).
3. Top findings: the few must-handle cases with reproduction steps.
4. Categories skipped and why.
5. Open questions with owners.

Example rows (prorated refund on subscription cancellation):

| ID | Category | Case | Current behaviour (evidence) | Expected / question | Rank | Home |
|---|---|---|---|---|---|---|
| EC-1 | Money | 3 cancellations on a 10.00 plan produce 3.33 + 3.33 + 3.33 refunded vs 10.00 charged | Rounds each refund half-up (`billing/refund.py:42`) | Q-1: who absorbs the remainder cent? | Must handle | Criterion + unit test |
| EC-2 | Time/DST | Cancellation at 02:30 local on a spring-forward day | `datetime` built from naive local time (`billing/period.py:18`) | Resolve with zone-aware arithmetic; test both DST transitions | Must handle | Unit test, injected clock |
| EC-3 | Retries | Payment provider times out on refund, client retries | No idempotency key passed (`clients/psp.py:77`) | One refund per request ID | Must handle | Idempotency key + integration test |
| EC-4 | Lifecycle | Cancel an already-cancelled subscription | Returns 500 (reproduced locally) | 409 with no second refund | Handle | API test |

Write every row at this level of concreteness: a value or timing a tester can reproduce, a code location, and a decision or a question with an owner.

## Failure conditions

Stop and ask instead of guessing when:

- The expected behaviour for a must-handle case is a product or financial decision (rounding policy, cut-off time zone, which write wins).
- The concurrency or deployment model cannot be determined and changes whether a race is possible.
- Verifying a case would require touching a shared or production system.
- The scope is so broad that a sweep would be shallow; propose the riskiest flow instead.
