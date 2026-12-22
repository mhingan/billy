---
name: requirements-to-spec
description: Turn a vague request, ticket or conversation into a testable specification with problem statement, goals and non-goals, actors, ID-tagged functional requirements, NFRs, open questions and traceability. Use when a ticket is too ambiguous to build or estimate.
license: MIT
metadata:
  title: Requirements To Spec
  version: "0.1.0"
  status: experimental
  tags: requirements, specification, traceability, product, scoping
  tested-with: claude-code
---

# Requirements To Spec

## Purpose

Most rework starts in the ticket, not the code: "make export faster", "add SSO", "let managers approve refunds". Each hides unstated actors, undefined terms, silent scope, and success criteria nobody can test. This Skill converts that input into a specification where every requirement has an ID, a single testable statement, a source, and a known status (confirmed, assumed, or open), so that implementation, estimation and testing all work from the same document.

The spec is a contract about *what* and *why*. It deliberately leaves *how* to design, except where a constraint is real and sourced (regulation, an existing integration, a platform limit).

## When to use

- A ticket, chat thread, meeting note or stakeholder email must become something an engineer can implement and a tester can verify.
- An estimate is requested but scope, actors or "done" are unclear.
- Two stakeholders describe the same feature differently and the disagreement needs to be made visible.
- An existing feature is being rewritten and its implicit behaviour must be written down before it is lost.

Do not use for:

- Deciding *whether* the problem is worth solving or reframing it (`problem-framing`), or running interviews to gather raw needs (`requirements-elicitation`).
- Writing detailed Given/When/Then criteria for each requirement (`acceptance-criteria-design`); this Skill produces the requirement list those criteria attach to.
- Exhaustive edge-case hunting (`edge-case-discovery`); this Skill records the obvious ones and links out.
- Splitting a large spec into deliverable slices (`feature-decomposition`) or deep NFR budgeting (`non-functional-requirements`).
- Recording a technical design choice (`architecture-decision-records`).

## Scope and boundaries

In scope: problem statement, goals and non-goals, actors and permissions, glossary of domain terms, functional requirements with IDs, NFRs with measurable thresholds, constraints, assumptions, open questions, traceability from source to requirement to verification.

Out of scope: UI mockups, technology choices, task breakdown, prioritisation frameworks, and committing the spec to any external tracker. The output is a document; publishing it is a human decision.

## Preconditions

Inspect before writing:

1. **Every source artefact**: the ticket, linked tickets, comments, screenshots, Slack excerpts. Quote and cite them; do not paraphrase into certainty.
2. **The current system**: search the codebase for the feature area (route names, model names, feature flags, existing tests). Existing behaviour is the default baseline; a spec that contradicts it without saying so is wrong.
3. **Existing domain vocabulary**: models, enums, API field names, docs. Reuse names the code already uses, or flag the mismatch.
4. **Who can answer questions**: the requester and any owner named in the ticket. If nobody is reachable, every unresolved point becomes an explicit assumption.
5. **Repository conventions**: is there a `docs/specs/`, an RFC folder, or a spec template already? Use it instead of the bundled one.

## Workflow

1. **Extract raw statements.** List every claim from the sources verbatim with a source tag (`[T-123 description]`, `[comment 2026-03-04 PM]`). Do not interpret yet.
2. **Write the problem statement** in 2-4 sentences: who is affected, what they cannot do or what it costs today, and how we would know it is solved. If the sources only describe a solution ("add a button"), ask or infer the underlying problem and mark it `assumed`.
3. **Set goals and non-goals.** Goals are outcomes, each with an observable signal. Non-goals are things a reasonable reader might expect but that are explicitly excluded; each non-goal must close off a real ambiguity, not pad the list.
4. **Identify actors** (human roles, external systems, scheduled jobs) and what each may do. Permissions belong here, not scattered through requirements.
5. **Build the glossary.** Any noun that could mean two things ("account", "active", "customer", "order total") gets one definition. Disagreements between sources become open questions.
6. **Write functional requirements** as `FR-<n>`: one behaviour per ID, stated as "The system shall ..." or "<Actor> can ...", with trigger, condition and observable result. Apply the testability checks in the Decision criteria table to each one.
7. **Write NFRs** as `NFR-<n>` only when there is a sourced or defensible threshold (latency percentile and load, availability, data retention, audit, accessibility level, supported locales). An NFR without a number is an open question, not a requirement.
8. **Record constraints and assumptions** separately. Constraints are imposed and sourced; assumptions are our guesses and each needs an owner to confirm.
9. **List open questions** as `Q-<n>` with: the question, why it matters (which FR/NFR it blocks), options if known, and who can answer. Order by how much scope each answer moves.
10. **Add traceability**: a table mapping source -> requirement IDs -> planned verification (test type or acceptance criteria reference). Every FR must trace to a source or be labelled `derived` with the reasoning.
11. **Run the self-review** in Verification, then fill [assets/spec-template.md](assets/spec-template.md) (or the repo's template).

## Decision criteria

Testability checks for each requirement:

| Smell | Example | Rewrite towards |
|---|---|---|
| Vague adjective | "fast", "intuitive", "secure", "scalable" | Measurable threshold, or move to open questions |
| Compound requirement | "Users can export and email reports" | Split into two IDs |
| Hidden actor | "Reports can be deleted" | Name who can delete, and who cannot |
| Implementation as requirement | "Use Redis to cache results" | State the need ("results visible within 2 s of save"); keep Redis only if it is a real constraint |
| Unbounded quantifier | "all", "any", "never" without scope | State the population and the exception handling |
| Unverifiable negative | "The system shall not fail" | Specify the behaviour on failure |
| Undefined term | "active users" | Glossary entry with the exact rule |

When to record vs. resolve:

| Situation | Action |
|---|---|
| Source answers it | Write the requirement, cite the source |
| Codebase answers it (existing behaviour) | Write it as `confirmed (existing behaviour)`, cite file/test |
| Low impact, conventional answer exists | Write it as `assumed`, state the convention, assign a confirmer |
| Changes scope, cost, legal exposure or data handling | Open question; do not guess |

Spec depth: a one-day change needs problem, 3-8 FRs and open questions; a multi-team feature needs the full template. State which depth you chose and why.

## Safety requirements

- Do not post, edit or transition tickets, or message stakeholders, without explicit human approval of the exact content.
- Do not copy personal data, customer names, credentials or production data samples from tickets into the spec; use synthetic examples.
- Flag requirements touching personal data, payments, authentication, authorisation or retention as needing review by the relevant owner (security, privacy, legal); do not invent compliance requirements or claim compliance.
- Never present an assumption as a confirmed requirement. Status labels are mandatory.

## Verification

Before handing over, check and report:

1. Every FR and NFR has a unique ID, a status (`confirmed`, `assumed`, `open`), and a source or `derived` note. A quick check: `grep -cE '^\| ?FR-[0-9]+' spec.md` against the number of rows you intended.
2. Each FR can be turned into at least one pass/fail check without asking the author; write that check in the traceability table or mark the FR as needing criteria.
3. Every glossary term is used consistently: search the spec for synonyms you rejected.
4. Every non-goal corresponds to something a source or reader could plausibly expect.
5. Every claim about existing behaviour is backed by a file path, test or observed output. If you could not run or read it, say so.
6. Read the spec as the tester, then as the person who wrote the ticket: would the requester recognise their need; could the tester start writing cases today?

If stakeholders are unavailable, the spec is a draft: say so explicitly at the top and list the questions blocking sign-off.

## Expected output

A spec document (Markdown) based on [assets/spec-template.md](assets/spec-template.md):

1. Header with status (draft / in review / agreed), owner, sources, last updated.
2. Problem statement, goals with signals, non-goals.
3. Actors and permissions; glossary.
4. Functional requirements table (ID, requirement, status, source, priority if given).
5. NFRs with thresholds; constraints; assumptions with confirmers.
6. Open questions ranked by impact, each with blocked IDs and an answerer.
7. Traceability table and out-of-scope edge cases deferred to other work.
8. A short summary to the user: what was decided, what is assumed, what blocks agreement.

## Failure conditions

Stop and ask instead of guessing when:

- The sources describe two incompatible behaviours and both have authority.
- The problem cannot be stated without inventing the user's motivation, and the answer would change the goals.
- A requirement implies legal, regulatory, financial or security obligations no source mentions.
- The feature changes existing behaviour other teams or customers depend on, and nobody has acknowledged the change.
- More than a handful of open questions each change scope materially; deliver the question list first rather than a speculative spec.
