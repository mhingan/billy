---
name: architecture-decision-records
description: Decide when an architecture decision needs a record, then write, store and maintain MADR-style ADRs with options, consequences, status lifecycle and supersession links, and lint the ADR directory. Use when making or reviewing a significant technical decision.
license: MIT
metadata:
  title: Architecture Decision Records
  version: "0.1.0"
  status: experimental
  tags: adr, architecture, decision-making, documentation, madr
  tested-with: claude-code
---

# Architecture Decision Records

## Purpose

Six months after a decision, the code shows *what* was chosen but not *why*, what else was considered, or which constraint made the obvious alternative wrong. Teams then either re-litigate settled questions or, worse, reverse a decision without knowing the constraint still holds. An Architecture Decision Record (ADR) is a short, immutable, versioned document capturing one decision: its context, the options considered, the choice, and its consequences.

This Skill decides whether a decision deserves an ADR, writes it in a MADR-style structure ([assets/adr-template.md](assets/adr-template.md)), places it in the repository next to the code it governs, and keeps the log consistent as decisions are superseded. MADR (Markdown Architectural Decision Records, https://adr.github.io/madr/) is the reference format; the original idea is Michael Nygard's 2011 post "Documenting Architecture Decisions". Adapt to the repository's existing convention if one exists.

## When to use

- A choice is being made that is costly to reverse: datastore, messaging model, service split, authentication approach, public API style, framework, build or deployment model, tenancy model.
- A pull request introduces a cross-cutting pattern (new dependency class, new layer, new integration style) that others will copy.
- A previous decision is being revisited, reversed or replaced.
- A team keeps re-discussing the same question, or onboarding engineers ask "why is it like this?".

Do not use for:

- Recording the requirements a decision must meet (`requirements-to-spec`, `non-functional-requirements`).
- General design documents or RFCs that explore a whole system; an ADR records one decision and may link to such documents.
- Mapping system context or bounded contexts (`system-context-mapping`, `bounded-context-design`); those analyses often *produce* ADRs.
- Automated enforcement of the decision in CI (`architecture-fitness-functions`).

## Scope and boundaries

In scope: the "is an ADR warranted" decision, writing and reviewing ADRs, choosing location and numbering, status transitions, supersession links, an index, and linting the directory with the bundled script.

Out of scope: making the decision on behalf of the owners, publishing ADRs to wikis or external tools, and changing accepted ADRs' substance. Accepted ADRs are immutable except for status and link updates.

## Preconditions

1. **Existing log**: look for `docs/adr/`, `docs/decisions/`, `doc/architecture/decisions/` (adr-tools default), `adr/`, or `architecture/` (`rg -l -i "^#+ *status" --glob "*.md"`). Match its numbering, filename and template.
2. **Related decisions**: search the log for the topic. A new ADR may supersede or refine an existing one; it must not silently contradict it.
3. **Decision owners and process**: who approves (tech lead, architecture group, the team), and whether ADRs go through pull request review.
4. **Drivers**: requirements, NFR thresholds, constraints, deadlines, team skills and budget that shape the choice. Gather sources rather than paraphrasing from memory.
5. **Evidence available**: benchmarks, spikes, incident reports, vendor documentation. Claims in the ADR should point to these.

## Workflow

1. **Apply the warrant test** (Decision criteria). If it fails, a code comment, PR description or README note is the right home; say so and stop.
2. **Frame the decision as a question** in the title context: "How do we deliver domain events to other services?" The ADR title states the answer as a short imperative phrase: "Use transactional outbox with Kafka for domain events".
3. **Write context and drivers**: forces at play, constraints, and the requirements the options are judged against. No solution language yet.
4. **List at least two genuine options**, including "do nothing / keep current approach" when it is viable. A single-option ADR is a justification, not a decision record.
5. **Evaluate each option against the drivers**: pros, cons, and unknowns. Use a comparison table when there are three or more drivers. Cite evidence; mark opinions as such.
6. **State the decision** and the main reason in one or two sentences, referencing the drivers that decided it.
7. **Write consequences**: positive, negative, and follow-up work (migrations, new runbooks, skills to acquire, fitness functions to add). Negative consequences are mandatory; every real decision has some.
8. **Set metadata**: status (usually `proposed` until approved), date, deciders, consulted, and links to related ADRs, issues and design docs.
9. **File it**: next free number (`NNNN-kebab-title.md`), never reusing numbers of rejected or deleted ADRs; update the index if the repo keeps one.
10. **Handle supersession** when replacing an earlier decision: the new ADR says `Supersedes ADR-NNNN` as a relative Markdown link to the old file; the old ADR's status becomes `Superseded by ADR-MMMM`, linked the same way, with no other change to its body.
11. **Lint the log**: `python3 scripts/lint_adrs.py docs/adr` reports numbering gaps, duplicate numbers, missing or unknown status, superseded ADRs without a successor, one-sided or dangling supersession links and broken relative links. It is read-only and heuristic.

## Decision criteria

Warrant test - write an ADR when at least one holds:

| Criterion | Example |
|---|---|
| Expensive or slow to reverse | Choice of primary datastore; event schema format |
| Affects more than one team or service | Shared auth approach; API style guide |
| Introduces a pattern others will copy | First use of CQRS, a new queue, a new frontend framework |
| Trades off a quality attribute deliberately | Accepting eventual consistency for availability |
| Was contested or had a non-obvious winner | Two senior engineers disagreed; the cheaper option lost |

Skip the ADR for: library choices confined to one module and easy to swap, style preferences enforced by linters, and decisions fully dictated by an external constraint with no options (record the constraint instead).

Status lifecycle:

| From | To | When | Edit allowed |
|---|---|---|---|
| (new) | proposed | Draft opened for review | Everything |
| proposed | accepted | Deciders approve | Everything until merge |
| proposed | rejected | Deciders decline; keep the file so the reasoning survives | Status, reason |
| accepted | deprecated | Decision no longer applies, nothing replaces it | Status, note, date |
| accepted | superseded | A newer ADR replaces it | Status and "Superseded by" link only |

Storage location:

| Situation | Location |
|---|---|
| Single repo, decisions about that code | `docs/adr/` (or the existing folder) in the same repo, reviewed via PR |
| Monorepo with independent components | Per-component `docs/adr/` plus a root log for cross-cutting decisions |
| Decision spans many repos | Dedicated architecture repo; link from each affected repo's README |

## Safety requirements

- Do not mark an ADR `accepted`, or change another ADR's status, without explicit approval from the named deciders; an agent may draft `proposed` ADRs only.
- Never rewrite the body of an accepted ADR to change history; write a new ADR that supersedes it.
- Do not include secrets, internal hostnames, credentials or customer data in ADRs; they are long-lived and widely read. Reference systems by role.
- Do not delete ADRs, including rejected ones, without approval; deletion breaks numbering and loses reasoning.

## Verification

1. Run `python3 scripts/lint_adrs.py <adr-dir>` and resolve or explain every finding. Exit code 0 means no findings; it does not prove the content is sound.
2. Check the ADR content: at least two options; every driver is referenced in the evaluation; negative consequences present; decision traceable to drivers.
3. For supersession, open both files and confirm the reciprocal links render and point to the right numbers.
4. Search the codebase for code governed by the decision and confirm the ADR is discoverable from it if the repo uses such links (e.g. a comment `See ADR-0012`), or from the index.
5. If the lint script cannot be run here, state that and perform checks 2-3 manually.

## Expected output

1. Warrant verdict with the criterion that triggered it (or the alternative home if no ADR is needed).
2. The ADR file content based on [assets/adr-template.md](assets/adr-template.md), with filename and number.
3. Edits to superseded ADRs (status and link lines only) and to the index, if any.
4. Lint output and any remaining findings explained.
5. Items needing human approval: status change to accepted, deciders, unresolved options.

## Failure conditions

Stop and ask instead of guessing when:

- The deciders or approval process are unknown and the ADR would otherwise be marked accepted.
- The new decision contradicts an accepted ADR and nobody has agreed to supersede it.
- The drivers conflict (for example cost vs a stated availability target) and the priority between them is not given.
- Only one option is on the table and the user cannot say why alternatives were excluded; ask rather than invent straw-man options.
