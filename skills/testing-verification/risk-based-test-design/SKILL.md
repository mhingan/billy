---
name: risk-based-test-design
description: Design a test strategy for a change or system by ranking risks on likelihood and impact, mapping each risk to the cheapest test level that can detect it, allocating depth and stating what is not tested and why. Use when planning tests for a feature or release.
license: MIT
metadata:
  title: Risk-Based Test Design
  version: "0.1.0"
  status: experimental
  tags: testing, test-strategy, risk-analysis, test-planning, quality
  tested-with: claude-code
---

# Risk-Based Test Design

## Purpose

Test effort is finite and failures are not equally expensive. A suite that gives every function the same coverage spends most of its budget on code that rarely breaks and rarely matters, while the payment rounding path or the permission check gets one happy-path test. This Skill produces a test plan where every test exists because it mitigates a named risk, every high risk has a detector at an appropriate level, and the risks deliberately left untested are written down with a reason and an owner.

## When to use

- Planning tests for a new feature, a significant refactor, a migration or a release candidate.
- Reviewing a pull request whose tests look thorough by line count but may miss the dangerous behaviour.
- Deciding where to spend limited QA or automation time before a deadline.
- Writing or revising exit criteria for a release.

Do not use for: the mechanics of a single technique once chosen (`property-based-testing`, `contract-testing`, `mutation-testing`, `state-transition-testing`), end-to-end journey selection (`critical-user-journey-testing`), test data provisioning (`test-data-engineering`), performance budgets (`load-stress-capacity-testing`), or speeding up an existing slow suite (`test-suite-optimization`).

## Scope and boundaries

In scope: risk identification and scoring, risk-to-test-level mapping, depth allocation, explicit exclusions, exit criteria, and how the plan is verified against the code.
Out of scope: writing every test (the plan names them; implementation follows), organisational QA process design, and accepting residual risk on behalf of the business. Risk acceptance is a human decision; this Skill only makes it explicit.

## Preconditions

Inspect before scoring anything:

1. **The change surface.** For a change: `git diff --stat <base>...HEAD` and the full diff of non-generated files. For a system: entry points, modules owning money, identity, authorization, persistence and external integrations.
2. **Defect history.** `git log --format='%h %s' -- <path>` filtered for `fix|bug|revert|hotfix|incident`; issue tracker labels; postmortems. Files that were fixed repeatedly are evidence of likelihood, not anecdote.
3. **Churn and complexity.** Recent commit counts per file (`git log --since=6.months --name-only --format= | sort | uniq -c | sort -rn | head`) and obviously complex units (deep branching, concurrency, date/time, currency, parsing).
4. **Existing tests** for the affected area, which level they run at, and whether they actually assert on the risky behaviour (read them; do not infer from file names or coverage percentages).
5. **Consumers and blast radius.** Who calls this: public API clients, other services, batch jobs, mobile clients that cannot be force-updated.
6. **Release mechanism.** Feature flag, canary, instant rollback, or a mobile/firmware release that cannot be reverted quickly. Recoverability changes impact.

If defect history or usage data is unavailable, say so and score likelihood from structural signals only, marked as lower confidence.

## Workflow

1. **List risks as failure statements**, not features: "a refund larger than the original charge is accepted", "a user from tenant A reads tenant B's invoice", "a retry after timeout creates a duplicate order". Each risk names the trigger, the faulty behaviour and who is harmed. Use the prompt list in [references/risk-catalogue.md](references/risk-catalogue.md) to avoid blind spots.
2. **Score likelihood (1-3)** from evidence: changed in this diff, defect history, churn, complexity, new dependency, concurrency or time involved, low existing test signal. Write the evidence next to the score.
3. **Score impact (1-3)** from consequence: data loss or corruption, security or privacy breach, money, legal or regulatory exposure, number of users affected, and recoverability (can it be rolled back or repaired, is the damage silent).
4. **Compute priority = likelihood x impact** (1-9) and sort. Override the product when a single dimension is extreme: an impact-3 risk that is silent and irreversible (data corruption, leaked data) is treated as high even at likelihood 1. Record the override and why.
5. **Map each risk to the lowest test level that can detect it** using the table in Decision criteria. A risk is only covered if a specific test would fail when the risk materialises. Name the test (existing or new) per risk.
6. **Allocate depth by priority band:**
   - High (6-9 or overridden): multiple techniques (example tests on boundaries plus property-based or state-based tests), negative and adversarial cases, a test at the integration seam where the fault would actually occur, and a production-side detector (alert, invariant check, reconciliation job) where the risk can escape tests.
   - Medium (3-4): boundary and error-path examples at the lowest viable level; one integration test if the risk involves a seam.
   - Low (1-2): rely on existing tests, type checks or code review; often no new test.
7. **Write the "not tested and why" list.** For each excluded or partially covered risk: the reason (cost, impossible to reproduce pre-production, covered by a platform guarantee, accepted risk), the compensating control (monitoring, feature flag, manual check, staged rollout) and who accepted it. Unowned exclusions are a finding, not a decision.
8. **Define exit criteria** that are observable: all high-risk tests implemented and passing on the release commit; no open defects of severity X on affected paths; mutation score or targeted mutant review on high-risk modules where it was planned (`mutation-testing`); compensating monitors deployed before rollout. Avoid global coverage percentages as an exit criterion.
9. **Check the plan against the code** (see Verification) and revise scores where evidence contradicts them.

## Decision criteria

Risk to test level:

| Risk type | Lowest level that detects it | Notes |
|---|---|---|
| Calculation, parsing, validation, boundaries | Unit (examples plus properties) | Integration tests add cost without extra detection |
| State machine or lifecycle violation | Unit or component, state-based | Enumerate illegal transitions explicitly |
| Query correctness, transactions, constraints, migrations | Integration against a real database engine | In-memory fakes miss isolation and constraint behaviour |
| Serialization or schema drift between services | Contract test | Not e2e; see `contract-testing` |
| Authorization and tenant isolation | Integration through the real auth middleware | Unit tests of the policy alone miss wiring errors |
| Concurrency, idempotency, retries | Integration with induced duplicates or interleavings | Requires deterministic control of timing |
| Configuration, wiring, deployment | Smoke test in a deployed environment | Fast, few, run on every deploy |
| Multi-service user journey | E2E, a small number per critical journey | Expensive and flaky; never the only detector of a high risk |
| Load, latency, resource exhaustion | Performance test | Out of scope here; reference the budget |
| Behaviour only visible with real traffic | Production detectors, canary analysis | Record as compensating control |

Depth trade-offs:

| Situation | Prefer | Avoid |
|---|---|---|
| High impact, low likelihood, irreversible | Test plus production detector | Skipping because "it has never happened" |
| High likelihood, low impact, easily reverted | Cheap unit tests, rely on rollback | E2E coverage of cosmetic paths |
| Legacy code without tests in the change surface | Characterisation tests around the touched seam only | Retrofitting the whole module before the change |
| Third-party behaviour you do not control | Contract or recorded-fixture tests plus a timeout/fallback test | Live calls to the vendor in CI |
| Deadline forces cuts | Cut low band first, then reduce medium to boundaries only; document | Cutting negative tests of high risks |

## Safety requirements

- Do not lower an impact score to fit the schedule. If the plan cannot cover high risks in time, report that and let a human accept the residual risk in writing.
- Security, privacy and data-integrity risks may not be moved to "not tested" without a named human owner accepting them.
- Do not run destructive tests (data deletion, failover, load) against shared or production environments without explicit approval of the target and scope.
- When gathering defect history, do not copy customer data, credentials or incident-ticket personal data into the plan.

## Verification

1. **Traceability check:** every high and medium risk maps to at least one named test or a documented exclusion; every new test in the plan maps back to a risk. Tests with no risk are candidates for deletion, not additions.
2. **Detection check for high risks:** for each, demonstrate the test fails when the fault is present. Temporarily inject the fault locally (flip the comparison, remove the authorization check, drop the idempotency key) and run the test, or run a targeted mutation tool on that module. Revert the injection; never commit it.
3. **Run the named tests** with the project's actual command and report real outcomes. List tests that were planned but not yet written.
4. **Change-surface check:** every non-trivial file in `git diff --stat` appears in at least one risk or is explicitly marked low risk with a reason.
5. **Level sanity check:** no high risk is detected only by e2e tests; no pure-logic risk is tested only through the UI.

If fault injection or test execution is not possible in the current environment, state which risks remain unverified and do not describe them as covered.

## Expected output

A test plan containing:

1. Scope: the change or system, base commit, and evidence sources used (and missing).
2. Risk register table: id, failure statement, likelihood with evidence, impact with reason, priority, override note.
3. Mapping table: risk id, test level, technique, test name (existing or new), status (exists, to write, excluded).
4. Not tested and why: risk id, reason, compensating control, accepted by.
5. Exit criteria for this change or release.
6. Verification evidence actually gathered (commands and results) and items still outstanding.

A template is in [references/plan-template.md](references/plan-template.md).

## Failure conditions

Stop and ask instead of guessing when:

- The impact of a failure depends on business facts not in the repository (contractual SLAs, regulatory classification of the data, money limits).
- The change touches a system whose consumers are unknown and a breaking change cannot be ruled out.
- High risks cannot be covered before the deadline and no one has been named to accept the residual risk.
- The only possible detector for a high risk requires access to production data or environments that have not been approved.
