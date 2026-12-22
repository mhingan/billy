---
name: safe-refactoring
description: Restructure existing code without changing its behaviour - characterization tests first, small reversible steps, mechanical refactorings via IDE or codemods, strangler fig and branch by abstraction, refactor commits kept apart from behaviour changes. Use when reshaping code that must keep working.
license: MIT
metadata:
  title: Safe Refactoring
  version: "0.1.0"
  status: experimental
  tags: refactoring, characterization-tests, strangler-fig, codemods, legacy-code
  tested-with: claude-code
---

# Safe Refactoring

## Purpose

A refactoring is a change to structure that preserves observable behaviour. Most refactorings that break production were not refactorings: they mixed a behaviour change into a large diff, relied on tests that did not cover the touched paths, or rewrote by hand what a tool could have transformed mechanically. This Skill makes behaviour preservation provable: pin current behaviour with characterization tests, move in small steps that each keep the build green, prefer tool-driven transformations, isolate structural commits from behaviour commits, and verify with tests, type checks, golden outputs and diff review.

## When to use

- Extracting, moving, renaming, splitting or merging functions, classes, modules or packages.
- Untangling a hotspot before adding a feature to it ("make the change easy, then make the easy change").
- Replacing an internal implementation incrementally (strangler fig, branch by abstraction, parallel run).
- Reviewing a pull request labelled "refactor" to check that it really preserves behaviour.

Do not use for: planned migrations off a deprecated library, framework or API version (`deprecated-api-migration`), dependency version upgrades (`dependency-upgrade-strategy`), understanding an unfamiliar system before touching it (`legacy-codebase-discovery`), deciding which debt is worth paying (`technical-debt-prioritization`), or database schema changes (`database-schema-evolution`). Bug fixes and feature changes may follow a refactoring but are separate commits under their own review.

## Scope and boundaries

In scope: safety net assessment, characterization and golden-master tests, choice and sequencing of refactoring moves, codemod/IDE usage, incremental replacement patterns, commit and PR structure, verification.
Out of scope: changing externally visible behaviour (API shapes, outputs, error codes, timing guarantees) - those are behaviour changes, even when motivated by cleanup; performance work beyond "no regression" (`performance-regression-analysis`).

## Preconditions

1. Define "behaviour" for this code: return values, outputs, side effects (writes, messages, logs that are parsed, metrics), exceptions and error codes, ordering, performance envelopes callers rely on. Write it down.
2. Inspect the existing safety net for the exact code to touch: which tests execute it (use coverage locally), whether they assert outcomes or only run code, whether they pass reliably now. A flaky suite is not a safety net.
3. Find all callers, including dynamic ones (reflection, string dispatch, DI config, serialization by class or field name, templates, public API consumers outside the repo). Public or published interfaces need compatibility shims or are out of scope.
4. Check available tooling: language server/IDE refactorings, codemod frameworks (for example jscodeshift, ts-morph, LibCST, Bowler, OpenRewrite, Comby, `gofmt -r`/`gopls rename`, Roslyn analyzers), type checker, linters, formatter.
5. Check the working tree (`git status`) and agree the branch and PR strategy; do not mix with unrelated pending changes.

## Workflow

1. **State the goal structure** and the reason (the change it enables, the defect class it removes). Refactoring without a target tends to churn.
2. **Build the safety net first** ([references/characterization-and-verification.md](references/characterization-and-verification.md)):
   - characterization tests that assert what the code does today, including odd behaviour and bugs (mark known bugs, do not fix them now);
   - golden-master/approval tests for complex outputs (reports, rendered documents, serialized payloads), with scrubbers for timestamps and ids;
   - contract tests at module boundaries that will move.
   Confirm each new test fails when the behaviour is deliberately altered (mutate locally, then revert), so it actually guards something.
3. **Plan the sequence** as small named moves (extract function, inline variable, move method, introduce parameter object, replace conditional with polymorphism, split module). Each step compiles, passes tests and could be merged on its own.
4. **Prefer mechanical transformations**: IDE/language-server refactorings for renames, moves and signature changes; codemods for repeated patterns across many files. Run the codemod, review a sample of its diff plus all files it skipped or failed on, and commit the codemod script or command in the PR description so reviewers can reproduce it.
5. **For larger replacements**, pick an incremental pattern ([references/incremental-replacement-patterns.md](references/incremental-replacement-patterns.md)):
   - *branch by abstraction*: introduce an interface over the old implementation, move callers to the interface, build the new implementation behind it, switch (optionally per caller or behind a flag), remove the old one;
   - *strangler fig*: route a slice of traffic or functionality to the new component at a seam (router, facade, proxy), grow the slice, retire the old path;
   - *parallel run*: execute old and new, compare results, serve the old until differences are explained.
6. **Run the narrowest checks after every step** (affected tests, type check for touched modules), and the full suite before each commit.
7. **Commit discipline**: one refactoring move or codemod run per commit, message prefixed consistently (e.g. `refactor:`), no behaviour change in those commits. If a bug is found, write it down, finish or park the refactoring, then fix it in a separate commit with its own test. Formatting-only changes go in their own commit and can be added to `.git-blame-ignore-revs` where the project uses it.
8. **Review the diff as a reviewer would**: every hunk is explained by a named move; no stray logic edits, changed literals, reordered side effects, widened exception handlers or altered defaults.
9. **Remove scaffolding** introduced for the transition (adapters, flags, old implementation) in a planned follow-up, and track it so it does not become permanent.

## Decision criteria

| Situation | Prefer | Avoid |
|---|---|---|
| No tests cover the code | Characterization/golden tests first, at the highest stable seam | Refactoring "carefully" without a net |
| Code is untestable as is (hard-wired I/O, globals) | Minimal, tool-assisted seam creation (extract method, parameterize dependency), then tests | Large redesign to make it testable in one go |
| Rename/move across many files | IDE/language-server refactoring or codemod | Search-and-replace by regex on identifiers |
| Repeated syntactic pattern across the codebase | Codemod with dry run and reviewed sample | Hand edits in dozens of files |
| Replacing a subsystem | Branch by abstraction or strangler fig with a switch point | Big-bang rewrite merged at once |
| High-risk computation (money, permissions) | Parallel run with result comparison before switching | Trusting unit tests alone |
| Dynamic language, weak types | More characterization tests, runtime assertions in tests, static analysis | Relying on the type checker |
| Public/published API is affected | Keep old signature as deprecated wrapper; plan removal separately | Changing it inside a refactor PR |
| Refactor and fix both needed | Two PRs or at least two commits, refactor first | One mixed commit |

Signs the work has stopped being a refactoring (split it out or stop):

- a test expectation must change for the suite to pass;
- an output, error message, status code, log line or metric name differs;
- an I/O call is added, removed or reordered;
- a dependency version, configuration default or feature flag value changes.

Trade-off to state explicitly: more, smaller steps cost reviewer and CI time but make each step reviewable and revertible; a large refactor saves calendar time only if nothing goes wrong.

## Safety requirements

- No behaviour change inside refactoring commits; any intentional change is a separate, labelled commit with its own test and review.
- Do not weaken, delete or loosen existing tests to make a refactoring pass; a failing test after a refactor means behaviour changed or the test was coupled to structure - investigate, and get reviewer agreement before changing such a test.
- Do not overwrite unrelated uncommitted work; do not run codemods over vendored, generated or third-party code.
- Changes to public APIs, serialized formats, database names or message schemas are not refactorings; stop and treat them as compatibility work with owner approval.
- Pushing, merging and deploying need explicit human approval.

## Verification

Evidence per step and for the whole change:

1. Characterization and golden tests pass before the first refactoring commit and after the last, unchanged (show they were committed first).
2. Mutation check: each new characterization test was shown to fail when behaviour was deliberately altered, then reverted.
3. Full test suite, type checker and linters pass on every commit (or at least the final commit and each PR boundary), with commands and outcomes recorded.
4. Diff review: refactor commits contain only named moves; `git diff --stat` and, for formatting-heavy changes, a whitespace-insensitive diff (`git diff -w`) to expose real edits.
5. Golden outputs compared byte-for-byte (after scrubbing volatile fields) for representative inputs, including edge cases and error paths.
6. For incremental replacements: comparison metrics or logged mismatches from the parallel run or canary, with the switch criteria met.
7. Coverage of touched lines is at least as high after as before.

If tests cannot be run in this environment, say so, and do not describe the change as behaviour-preserving; describe it as unverified.

## Expected output

1. Goal structure and motivation.
2. Definition of preserved behaviour and the safety net (existing tests, added characterization/golden tests, gaps).
3. Ordered list of refactoring moves, with tool or codemod used for each.
4. Commit/PR plan separating refactors from behaviour changes; scaffolding and its removal plan.
5. Verification evidence actually gathered and checks outstanding.
6. Bugs discovered (not fixed in the refactor) and follow-ups.

## Failure conditions

Stop and ask instead of guessing when:

- Behaviour cannot be pinned down (no tests possible, outputs nondeterministic beyond scrubbing, side effects on shared systems) and the code is high-risk.
- A characterization test reveals behaviour that looks like a bug that callers may depend on; owners must decide whether it is a contract.
- The refactor requires changing a public or cross-service interface.
- Existing tests fail or flake before any change, so a green or red result would not mean anything.
- The requested "refactor" actually includes behaviour changes; split it and confirm the plan.
