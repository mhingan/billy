---
name: mutation-testing
description: Measure whether a test suite actually detects faults by running mutation testing scoped to changed or high-risk code, triaging surviving and equivalent mutants and controlling cost, with mutmut, Stryker and PIT as examples. Use when coverage looks high but test strength is doubtful.
license: MIT
metadata:
  title: Mutation Testing
  version: "0.1.0"
  status: experimental
  tags: testing, mutation-testing, test-adequacy, stryker, pitest, mutmut
  tested-with: claude-code
---

# Mutation Testing

## Purpose

Line coverage says code was executed, not that any test would notice if it were wrong. Mutation testing makes small, deliberate faults in the code (flip `<` to `<=`, replace a return value, delete a call) and reruns the tests; a mutant that no test kills marks behaviour the suite does not pin down. Used well, it is a targeted review tool for test adequacy on the code that matters. Used badly, it is an expensive score to chase. This Skill covers scoping, running, triaging survivors, recognising equivalent mutants and keeping the cost bounded.

## When to use

- Reviewing whether tests for a critical module (money, authorization, parsing, state transitions) are strong enough, especially when coverage is high.
- Checking a pull request's new tests actually constrain the new code.
- Deciding which tests to add after a refactor or before a risky change.
- Evaluating an AI-generated or legacy test suite whose assertions may be weak.

Do not use for: deciding which risks deserve tests (`risk-based-test-design`), writing generative tests to kill survivors once found (`property-based-testing` may help), speeding up the suite itself (`test-suite-optimization`), or CI runtime in general (`ci-pipeline-optimization`).

## Scope and boundaries

In scope: tool selection by ecosystem, scoping to changed or high-risk code, configuration for cost control, interpreting results, survivor triage, equivalent mutant handling, and when to gate on a score.
Out of scope: rewriting the test suite wholesale, fault-injection in running systems (chaos engineering), and mutation of production configuration.

## Preconditions

1. **A green, deterministic test suite.** Mutation testing on a flaky suite produces random kills and survivors. Run the relevant tests several times first; quarantine or fix flakes.
2. **Suite runtime for the target scope.** Total cost is roughly (number of mutants) x (time of the tests that cover each mutant). Measure the targeted tests' runtime before choosing scope.
3. **Ecosystem and tools present.** Python: mutmut, cosmic-ray. JavaScript/TypeScript/C#/Scala: Stryker variants. JVM: PIT (pitest). Rust: cargo-mutants. Check whether one is already configured.
4. **Change surface or risk list.** `git diff --name-only <base>...HEAD` for PR scope, or the high-risk modules from a risk register.
5. **Test-to-code mapping capability.** Tools that run only the tests covering each mutant (per-test coverage) are far cheaper; check the tool's coverage analysis option.

## Workflow

1. **Scope narrowly.** Pick the modules from the change surface or the high-risk list. Exclude generated code, logging, configuration constants, and code with no behaviour (DTOs, re-exports).
2. **Configure the tool for that scope only:**
   - mutmut: paths to mutate and the test command in its config section (`pyproject.toml` or `setup.cfg`); run `mutmut run`, list with `mutmut results`, inspect with `mutmut show <id>`. Configuration keys and the CLI changed in mutmut 3; check the installed version's docs.
   - StrykerJS: `mutate` globs in the Stryker config, `coverageAnalysis: "perTest"` where the test runner supports it, `incremental: true` to reuse previous results across runs; run `npx stryker run`. Stryker.NET supports a `--since` option to mutate only code changed relative to a git ref.
   - PIT: `targetClasses` and `targetTests` in the Maven or Gradle plugin, history files (`withHistory` or history input/output locations) for incremental analysis; run `mvn org.pitest:pitest-maven:mutationCoverage`.
3. **Run with a time limit and parallelism** (workers/threads) sized to the machine. Rely on the tool's timeout factor for mutants that cause infinite loops; they count as detected but note them.
4. **Read the report by status:** killed, survived, no coverage, timeout, compile/runtime error. "No coverage" is a coverage gap; handle it before reasoning about survivors.
5. **Triage every survivor** in scope using the table below. For each, decide: add or strengthen a test, accept as equivalent, accept as low value, or delete dead code. Write the decision down.
6. **Write tests for the real gaps.** Assert on the observable behaviour the mutant changed: the boundary value, the returned value, the side effect. Re-run the tool on that file to confirm the mutant is now killed.
7. **Record equivalents and accepted survivors** using the tool's suppression mechanism (for example Stryker disable comments, PIT exclusions, mutmut pragmas) with a reason, so they do not reappear in every run.
Worked example of a boundary survivor and the test that kills it:

```python
# code: free shipping from 50.00 inclusive
def shipping_fee(total):
    return 0 if total >= 50 else 5
# survivor: `>=` mutated to `>`; existing tests only used totals 20 and 100
def test_free_shipping_boundary():
    assert shipping_fee(50) == 0       # kills the `>` mutant
    assert shipping_fee(49.99) == 5    # kills a `<=`-style inversion
```

8. **Decide on gating** (see Decision criteria). If gating, gate on changed code with a threshold the team has calibrated from its own baseline, not an aspirational number.

## Decision criteria

Survivor triage:

| Survivor looks like | Usually means | Action |
|---|---|---|
| Boundary changed (`<` to `<=`) and nothing failed | Missing boundary test | Add tests at the exact boundary on both sides |
| Return value replaced (true/false, 0, null, empty) | Assertion missing or only checks "no exception" | Assert the value |
| Call removed (notify, save, audit log) | Side effect untested | Assert the interaction or resulting state |
| Arithmetic operator changed, tests pass | Inputs used make both operators agree (0, 1) | Use discriminating inputs |
| Condition negated in error handling | Error path untested | Add negative test |
| Change has no observable effect (equivalent mutant) | Not a test gap | Suppress with reason; consider simplifying code |
| Mutated code is unreachable | Dead code | Delete code, not add test |
| Logging, metrics, cache warm-up | Low value | Exclude by configuration |

Equivalent mutant signals: mutating a condition whose both branches produce the same result; `i < n` vs `i != n` in a loop that only increments by one; changes to a performance-only path (cache hit/miss with identical results). Equivalence is undecidable in general; spend a few minutes, then decide and document.

Cost and gating:

| Situation | Prefer | Avoid |
|---|---|---|
| Pull request | Mutate changed files or lines only; incremental mode | Full-codebase run on every PR |
| Critical module | Periodic full run of that module (nightly or weekly) | Ignoring it because the whole repo is too slow |
| Large legacy codebase | Start with one high-risk module, set a baseline | A global threshold that fails everything on day one |
| Gating | Threshold on changed code, calibrated to current baseline, ratcheted up | 100 percent score target; it rewards testing equivalents and trivia |
| Slow integration tests cover the code | Map unit tests to the module; exclude slow suites from mutation run | Running e2e tests per mutant |

The score is a signal for where to look, not an objective. A survivor list reviewed by a human is worth more than a number.

## Safety requirements

- Run mutation tools only in a disposable working copy or CI workspace. Most tools modify source files in place or in a copy; never run against a working tree with uncommitted changes you need, and confirm the tree is restored afterwards (`git status`, `git diff` empty).
- Never run mutation testing against tests that touch shared databases, real external services or production configuration; a mutated deletion or authorization check can cause real damage.
- Do not commit mutated code. If a run is interrupted, check for leftover mutations before committing.
- Do not suppress a survivor in security- or money-critical code without a written reason reviewed by a human.

## Verification

1. Baseline: show the targeted tests pass unmodified, ideally on several runs.
2. Show the tool's summary for the scoped run (mutants by status) and the command used.
3. For each survivor addressed, re-run the tool on that file and show the mutant now killed.
4. For each equivalent or accepted survivor, show the suppression and its reason.
5. After the run, `git status` and `git diff` show no leftover mutations in tracked files.

If the tool cannot run in the environment (missing dependency, runtime too long), perform manual mutation on the two or three highest-risk lines (edit, run tests, revert) and say that full mutation analysis was not executed.

## Expected output

1. Scope: files and modules mutated, tool and version, command, runtime.
2. Results: counts by status and the score for the scope, with the caveat that the score is scope-specific.
3. Survivor triage table: location, mutation, classification, action taken.
4. Tests added or changed, linked to the mutants they kill.
5. Configuration changes (scope, incremental mode, exclusions, thresholds) with reasons.
6. Recommendation on gating and cadence. More detail on tools in [references/tool-notes.md](references/tool-notes.md).

## Failure conditions

Stop and ask instead of guessing when:

- The test suite is flaky or red before mutation, and fixing it is outside the task.
- The estimated runtime for the requested scope exceeds the available CI budget by a wide margin; propose a narrower scope.
- Tests in scope require shared or production resources.
- A survivor in critical code may reflect intended behaviour that nobody can confirm.
- The team asks for a 100 percent mutation score gate; explain the cost and equivalent-mutant problem and get an explicit decision.
