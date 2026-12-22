# Characterization tests and verification

## Characterization tests

Goal: record what the code does now, not what it should do.

1. Pick the seam: the highest level that is stable across the planned refactoring (public function, HTTP handler, CLI command, job entry point). Tests at internal functions that will be moved or deleted will be rewritten anyway.
2. Choose inputs: typical cases, boundaries (empty, zero, max, unicode, null), error paths, and inputs taken from production-like data (anonymised). Coverage tools show which branches remain unexercised.
3. Write the test with a deliberately wrong expected value, run it, and paste the actual value as the expectation. Keep surprising results; annotate suspected bugs with a comment and a ticket, do not fix them now.
4. Assert side effects too: calls to collaborators (with fakes or spies), files written, messages published, log lines that are parsed downstream.
5. Prove the test guards behaviour: change the production code locally (flip a condition, alter a constant), confirm the test fails, revert. Mutation testing tools automate this where available (for example mutmut, Stryker, PIT).

## Golden master / approval tests

For large outputs (reports, HTML, PDFs converted to text, JSON payloads, SQL generated):

- Generate outputs for a fixed input set before refactoring; store them as approved files.
- Scrub nondeterminism before comparison: timestamps, random ids, ordering of unordered collections, absolute paths, floating point formatting.
- Compare byte-for-byte after scrubbing; any difference is either a behaviour change or a missing scrubber - decide explicitly.
- Approval-testing libraries exist for many languages (ApprovalTests and snapshot features in Jest, pytest plugins, Verify for .NET); a plain file comparison works too.

## Seams for untestable code

Minimal, low-risk moves that make code testable, done with tool support and verified by compilation and existing tests:

- Extract the pure computation from I/O into a function; test the function.
- Parameterize a hard-wired dependency (clock, random, HTTP client, DB session) with the current implementation as default.
- Wrap static/global access in a small adapter.
- Subclass-and-override for a test (temporary, in legacy OO code) when nothing else fits.

## Verification commands (adapt to the project)

| Check | Examples |
|---|---|
| Tests | the project's test command; run changed-area tests per step and the full suite per commit |
| Types | `mypy`/`pyright`, `tsc --noEmit`, `go vet`, compiler with warnings as errors |
| Lint/format | the project's configured linters; formatter in check mode |
| Diff review | `git diff --stat`, `git diff -w`, `git diff --color-moved` to see moved blocks as moves |
| Coverage | coverage on touched files before and after |
| Golden outputs | approved-file comparison after scrubbing |

Record the exact commands and results in the PR description.

## Reviewer checklist for "refactor" PRs

- Every hunk maps to a named move or a codemod in the description.
- No changed literals, default arguments, conditions, exception types, ordering of side effects, logging text parsed elsewhere.
- No new or removed I/O.
- Tests: none weakened or deleted; new characterization tests landed before the refactor commits.
- Public interfaces unchanged, or kept via deprecated wrappers.
