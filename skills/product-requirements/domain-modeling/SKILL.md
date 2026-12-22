---
name: domain-modeling
description: Build a domain model from code and conversations - ubiquitous language, entities vs value objects, aggregates with invariants, and domain events - then validate it against concrete scenarios. Use when domain terms are ambiguous or a model keeps breaking.
license: MIT
metadata:
  title: Domain Modeling
  version: "0.1.0"
  status: experimental
  tags: domain-driven-design, modeling, aggregates, invariants, ubiquitous-language
  tested-with: claude-code
---

# Domain Modeling

## Purpose

When the code says `Account`, sales says "customer", billing says "payer", and support says "workspace", every feature in that area pays a translation tax and every bug report is ambiguous. A domain model fixes the words first, then the shapes: which things have identity, which are just values, which rules must hold at every commit, and which facts the rest of the system needs to hear about.

This Skill extracts that model from existing code and from conversations or documents, makes the invariants explicit, draws aggregate boundaries around them, and then tries to break the model with real scenarios before anyone builds on it.

## When to use

- Starting a feature in an area where terms are used inconsistently across code, tickets and people.
- A model keeps growing special cases, nullable fields or `type` flags, or the same rule is enforced in several places with drift.
- Designing persistence or APIs for a new concept and needing to decide identity, lifecycle and consistency boundaries.
- Reviewing a pull request that introduces new entities, state machines or cross-entity rules.

Do not use for:

- Mapping relationships between teams or subsystems, context maps, or integration patterns between contexts (`bounded-context-design`). This Skill models inside one context; if two contexts are discovered, record the seam and hand over.
- Deciding service or module boundaries (`microservices-boundary-design`, `modular-monolith-design`).
- Database migration mechanics (`database-schema-evolution`).
- Writing requirements or acceptance criteria (`requirements-to-spec`, `acceptance-criteria-design`), although scenarios from those feed validation here.

## Scope and boundaries

In scope: glossary of domain terms, entities and value objects, aggregates and their invariants, lifecycle/state of key entities, domain events, commands, validation through scenarios, and the gap between the model and the current code.

Out of scope: framework choice, ORM mapping details, event bus infrastructure, and large refactors. Propose model changes and a migration direction; do not rewrite modules unless asked.

## Preconditions

1. **Code**: models, schemas, migrations, enums, state fields, validators and services in the area. Search for each candidate term (`rg -n -i "\bterm\b"`) to see every meaning it carries.
2. **Conversations and documents**: tickets, specs, support macros, meeting notes. Collect phrases verbatim with who said them.
3. **Rules already enforced**: database constraints, unique indexes, validation code, and checks in services. These are the invariants the system actually holds today.
4. **Write paths**: every place that creates or changes the key entities (APIs, jobs, admin tools, imports, scripts). Invariants that one path skips are not invariants.
5. **Concurrency facts**: which entities are modified concurrently and at what rate; this decides aggregate size.

## Workflow

1. **Collect terms.** Build a table: term, meaning(s), where it appears (code path, document, person). Mark terms with more than one meaning and meanings with more than one term.
2. **Agree the ubiquitous language.** For each concept pick one term and one definition, list rejected synonyms, and note where code names differ. Where two groups use the same word for genuinely different concepts, that is a likely context seam; record it rather than forcing one meaning.
3. **Classify each concept**:
   - *Entity*: has identity that persists while attributes change; you care *which* one it is.
   - *Value object*: defined only by its attributes, immutable, replaceable, compared by value (`Money`, `DateRange`, `Address` in most contexts).
   - *Domain service*: an operation that does not belong to one entity or value (pricing across products, transfer between accounts).
4. **List invariants** as testable statements: "an order's total equals the sum of its line totals minus discounts", "a seat is assigned to at most one attendee per event". For each, mark whether it must hold *immediately* (within one transaction) or *eventually*.
5. **Draw aggregates around immediate invariants.** An aggregate is the smallest cluster of entities and values that must change together to keep an immediate invariant true. One root, external references by ID only, one aggregate per transaction as the default.
6. **Model lifecycle.** For entities with status fields, list states and allowed transitions with the command that causes each; forbidden transitions are as important as allowed ones.
7. **Name domain events** as past-tense facts (`OrderPlaced`, `SeatReleased`) emitted when an aggregate changes in a way others care about. Eventual invariants across aggregates are kept by reacting to events.
8. **Validate against scenarios** (see Verification). Walk each scenario through commands, aggregates and events; every step must be expressible in the language and must not violate an invariant or require a two-aggregate transaction you did not plan for.
9. **Compare with the code** and list gaps: duplicated rules, invariants enforced on only some write paths, primitive obsession (raw `float` amounts, `str` emails), entities that should be values, oversized aggregates causing lock contention.

## Decision criteria

| Question | Lean towards | Signal |
|---|---|---|
| Entity or value object? | Value object | Two instances with the same attributes are interchangeable; no lifecycle |
| | Entity | Users refer to "this one"; history or status matters; attributes change over time |
| Same aggregate or separate? | Same | Rule must hold at every commit and spans both (sum of lines = total) |
| | Separate, linked by ID | Rule can tolerate delay; entities are edited by different actors concurrently; one side grows without bound |
| Enforce invariant where? | Aggregate root method + DB constraint | Immediate, single aggregate |
| | Event handler / process + reconciliation check | Spans aggregates or services |
| Status enum or separate types? | Enum + transition table | Same data in all states |
| | Separate types or sub-entities | Fields valid only in some states (shipped order has tracking; draft does not) |
| One term or two? | Two terms | Different rules, owners or lifecycles behind the same word |

Aggregate size trade-off: larger aggregates make invariants simple but serialise concurrent writes and load more data; smaller ones scale but move rules into eventual consistency, which needs compensation and monitoring. State which you chose and why.

## Safety requirements

- Do not rename database columns, tables, public API fields or event schemas as part of modeling; propose renames and route them through `database-schema-evolution` or `backward-compatibility` with approval.
- Use synthetic examples in scenarios; do not copy real customer records from production data or tickets.
- Treat invariants involving money, access rights or legal records as requiring owner sign-off before code relies on the new model.

## Verification

1. **Scenario walk-through.** Take at least five concrete scenarios including: the main success path, a rejection by an invariant, two actors changing related data concurrently, a cancellation or reversal, and a scenario from a real bug or support case if one exists. For each, write the command sequence, aggregate touched, events emitted, and the invariant checks. A scenario that needs two aggregates in one transaction or a term not in the glossary is a model defect to fix or justify.
2. **Invariant to evidence map.** For every invariant, cite where it is (or will be) enforced: method, constraint, or reconciliation query. Write a query that would detect violations in existing data, e.g. `SELECT o.id FROM orders o JOIN order_lines l ON l.order_id = o.id GROUP BY o.id, o.total HAVING o.total <> SUM(l.line_total);` and run it only against a local or approved copy.
3. **Write-path coverage.** List every write path from preconditions and confirm each goes through the aggregate root or is flagged.
4. **Language check.** Search code, spec and model for rejected synonyms; remaining hits are listed as rename candidates.
5. **Executable check where possible.** If the project has tests, express two or three invariants as unit tests on the aggregate (property-based where available) and run them. If not possible here, say so.

## Expected output

1. Glossary: term, definition, rejected synonyms, code name today.
2. Model: entities, value objects, aggregates (root, members, invariants with immediate/eventual), domain services, a text or Mermaid diagram.
3. Lifecycle tables for stateful entities (state, command, next state, forbidden transitions).
4. Domain events with the data each carries and who consumes them.
5. Scenario walk-throughs and their results.
6. Gap list against the current code, ranked by risk, with proposed direction.
7. Detected context seams handed over to `bounded-context-design`.

Example aggregate entry (event ticketing):

```text
Aggregate: EventSeating (root: EventSeating, id = event_id)
  Members: Seat (entity, id = section+row+number), SeatHold (entity)
  Values: SeatPosition, Money, HoldWindow (start, expiry)
  Invariants (immediate):
    I-1 a seat has at most one active hold or sale
    I-2 a hold expires at HoldWindow.expiry and frees the seat
  Commands: HoldSeats, ConfirmSale, ReleaseHold
  Events: SeatsHeld, SeatsSold, HoldExpired
  Outside, by ID only: Order (own aggregate), Customer
  Eventual: Order.total matches sold seat prices (OrderPriced handler + reconciliation query)
  Concurrency note: high contention at on-sale time; consider per-section aggregates if lock waits appear
```

Each aggregate entry must make the transaction boundary obvious: what is changed together, what is referenced by ID, and which rules are deliberately eventual.

## Failure conditions

Stop and ask instead of guessing when:

- Domain experts or sources disagree on a rule and the code enforces neither or both.
- An invariant's strictness (immediate vs eventual) is a business decision with financial or legal impact.
- The same term clearly maps to two contexts owned by different teams; the decision belongs to those teams.
- Validating the model would require querying production data without approval.
