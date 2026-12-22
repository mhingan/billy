---
name: acceptance-criteria-design
description: Write acceptance criteria that are testable and implementation-free, using Given/When/Then scenarios or rule tables, with explicit negative paths and a testability review. Use when a requirement or story needs pass/fail criteria before build or review.
license: MIT
metadata:
  title: Acceptance Criteria Design
  version: "0.1.0"
  status: experimental
  tags: acceptance-criteria, bdd, gherkin, testing, requirements
  tested-with: claude-code
---

# Acceptance Criteria Design

## Purpose

Acceptance criteria decide whether a change is done. Weak criteria ("works correctly", "handles errors gracefully", "user sees a nice message") push the real decisions into code review or production. Strong criteria are small, observable, pass/fail statements that a tester, a developer and the requester all read the same way, and that survive a rewrite of the implementation unchanged.

This Skill takes one requirement or story at a time and produces criteria in the form that fits it best: Given/When/Then scenarios for behaviour that unfolds over steps, rule tables for decision logic, and plain checklists for static properties.

## When to use

- A story or `FR-<n>` requirement exists and needs criteria before estimation, build, or test design.
- Existing criteria are being reviewed and read as vague, compound, or coupled to UI and implementation details.
- A bug report must be turned into a regression criterion that would have caught it.
- Behaviour must be pinned in executable specifications (Cucumber, behave, SpecFlow, pytest-bdd) and the scenarios need to be readable by non-engineers.

Do not use for:

- Turning a vague ticket into a requirement list with IDs, actors and open questions (`requirements-to-spec`). If there is no clear requirement yet, do that first.
- Systematically hunting for unusual inputs and failure modes (`edge-case-discovery`). This Skill covers the negative paths implied by the rule; feed it the output of edge-case discovery when depth is needed.
- Writing the automated tests themselves or designing state-machine coverage (`state-transition-testing`).

## Scope and boundaries

In scope: choosing the criteria format, writing scenarios and rule tables, covering happy, alternative and negative paths for one requirement, removing implementation leakage, testability review, mapping each criterion to a requirement ID.

Out of scope: test automation code, test data provisioning, UI copywriting, and changing the requirement itself. If writing criteria exposes a gap in the requirement, report it as a question; do not silently decide it.

## Preconditions

1. **The requirement and its source.** Know which `FR-`/story ID each criterion verifies. If the requirement is compound, split it before writing criteria.
2. **Glossary and actors.** Use the same names the spec and code use; criteria are a bad place to introduce new terms.
3. **Existing behaviour and tests.** Search the codebase for tests and feature files covering the area (`rg -l "Scenario:|Feature:" ` and the test directories). New criteria must not contradict current behaviour without saying so.
4. **Existing conventions.** If the repo has `.feature` files, match their step phrasing and tag conventions. If criteria live in tickets, match the team's format.
5. **The observable surface.** Know what a tester can actually observe: API responses, UI state, emitted events, stored records, emails. Criteria may only assert on observables.

## Workflow

1. **Restate the rule** in one sentence that names actor, trigger and outcome. If you cannot, the requirement is not ready; go back with questions.
2. **Pick the format** using the Decision criteria table. Mixing is fine: a rule table for the decision plus two or three scenarios for the flow around it.
3. **Write the main success criterion** first. One `When` per scenario: a single action or event. `Given` sets only the state that matters to the outcome; `Then` asserts observable results.
4. **Enumerate the rule's partitions.** For each condition in the rule, list the values that change the outcome (valid/invalid, below/at/above a limit, permitted/forbidden actor, present/absent). Each partition that changes the outcome gets a criterion or a table row.
5. **Cover negative paths deliberately**: forbidden actor, invalid input, precondition not met, dependency unavailable, duplicate submission, conflicting concurrent change where relevant. For each, state what the user observes *and* what must not happen (no record created, no charge, no email).
6. **Strip implementation leakage.** Replace button labels, CSS selectors, table names, HTTP library details and internal class names with domain terms and observable outcomes, unless the interface itself is the contract (a public API's status codes and fields are observable; an internal service call is not).
7. **Make values concrete.** Use example values (`a cart totalling 49.99 EUR`) and boundaries rather than abstractions (`a cart below the threshold`). Use `Scenario Outline` with `Examples` when only data varies.
8. **Run the testability review** below on every criterion and fix or flag failures.
9. **Map and hand off**: each criterion gets an ID (`AC-<FR>-<n>`), a link to its requirement, and a note on the expected test level (unit, API, end-to-end, manual). List questions that block any criterion.

## Decision criteria

Choosing the format:

| Behaviour shape | Format | Why |
|---|---|---|
| Sequence of user or system steps with a visible outcome | Given/When/Then scenario | Preserves context and ordering |
| Outcome depends on combinations of 2-4 conditions | Rule (decision) table | Makes missing combinations visible |
| Same flow, many data variants | Scenario Outline + Examples | Avoids copy-pasted scenarios |
| Static property (field limits, required fields, formats) | Checklist of rules | Scenarios add noise |
| Non-functional threshold | Measurable statement with conditions | "p95 under 300 ms at 50 req/s on endpoint X" |

Testability review, applied to each criterion:

| Check | Fails when | Fix |
|---|---|---|
| Observable | Asserts internal state, logs, or "is saved correctly" | Assert what an actor or API client can see |
| Binary | Uses "appropriate", "user-friendly", "quickly" | Concrete value, message key, or threshold |
| Single action | `When` contains "and then" or several actions | Split into scenarios |
| Independent | Depends on another scenario having run | Move required state into `Given` |
| Implementation-free | Names classes, tables, selectors, frameworks | Domain terms and observables |
| Negative side effects stated | Failure case only says "shows error" | Also state what must not change |
| Traceable | No requirement ID | Link it, or question why it exists |

Coverage rule of thumb: every outcome-changing partition of every condition appears at least once; every forbidden actor appears at least once; scenarios that differ only in data are collapsed into an outline.

## Safety requirements

- Do not edit tickets, feature files in shared branches, or test-management systems without explicit approval of the change.
- Use synthetic example data in criteria; never paste real customer records, tokens or production identifiers from tickets or logs.
- For authorisation, payment, and data-deletion rules, include the forbidden-actor and no-side-effect criteria explicitly and flag the criteria for review by the owning team.

## Verification

1. **Partition audit**: list each condition in the rule and the partitions you identified; show which criterion covers each. Any uncovered partition is either covered or justified.
2. **Rule-table completeness**: for a table with boolean conditions, the number of rows (after collapsing "don't care" entries) must account for all combinations; state which were collapsed and why.
3. **Leakage scan**: search the criteria for implementation terms, e.g. `rg -n -i "click|button|div|class|table|endpoint|redis|sql|null" criteria.md`, and justify each hit.
4. **Executable check** (when the repo has BDD tooling): run the runner in dry-run mode to confirm steps parse, e.g. `behave --dry-run` or `cucumber --dry-run`. If no tooling exists or it cannot be run here, say so.
5. **Read-back**: a reviewer who did not write the requirement should be able to predict pass/fail for each criterion. Where you cannot test this with a person, mark the criteria as unreviewed.

## Expected output

1. The rule restated in one sentence, with the requirement ID.
2. Criteria grouped as: main path, alternative paths, negative paths, non-functional (if any). Each with an `AC-` ID and suggested test level.
3. Rule tables where decision logic applies, with collapsed combinations explained.
4. Partition coverage list (condition -> partitions -> criteria IDs).
5. Questions raised about the requirement, and any edge cases deferred to `edge-case-discovery`.

Example of the expected style:

```gherkin
Scenario: Refund above the agent limit requires manager approval
  Given an order paid 250.00 EUR by card
  And a support agent with a refund limit of 100.00 EUR
  When the agent requests a refund of 150.00 EUR
  Then the refund is in status "awaiting approval"
  And no money is returned to the card
  And a manager sees the request in their approval queue
```

## Failure conditions

Stop and ask instead of guessing when:

- The requirement is compound, contradictory, or missing its actor, and the split changes behaviour.
- The expected outcome for a negative path is unknown (reject, queue, partially apply?) and each option has different user or financial impact.
- The only way to make a criterion observable is to rely on internal state; ask whether a test hook or observable event is acceptable.
- Criteria would contradict existing tests or documented behaviour and nobody has approved the change.
