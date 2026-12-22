---
name: property-based-testing
description: Find and write property-based tests - round-trip, invariant, oracle and model-based, metamorphic and idempotence properties - with sound generators, shrinking, stateful tests and reproducible seeds in CI, using Hypothesis and fast-check as examples. Use when example tests miss edge cases.
license: MIT
metadata:
  title: Property-Based Testing
  version: "0.1.0"
  status: experimental
  tags: testing, property-based-testing, hypothesis, fast-check, fuzzing, generators
  tested-with: claude-code
---

# Property-Based Testing

## Purpose

Example-based tests check the inputs the author thought of. Property-based tests state a rule that must hold for all inputs in a domain, generate many inputs, and shrink any failure to a minimal counterexample. They are most valuable exactly where humans are worst at enumerating cases: parsers, serializers, arithmetic, collections, state machines and anything with boundaries. The hard part is not the library but finding properties that are true, non-trivial and not a reimplementation of the code under test. This Skill gives a procedure for that, plus the generator, shrinking and reproducibility discipline that keeps such tests trustworthy in CI.

## When to use

- Code that transforms data with a natural inverse or invariant: encoders/decoders, parsers/printers, normalisers, sorting, pagination, money and date arithmetic.
- An optimised implementation that has a simple, slow reference (oracle) available.
- APIs or objects with state where sequences of operations matter (caches, queues, account balances, CRDTs).
- A bug report where the failing input was unusual and similar inputs probably also fail.

Do not use for: deciding where tests are needed (`risk-based-test-design`), measuring whether existing tests detect faults (`mutation-testing`), API compatibility between services (`contract-testing`), state-transition coverage design without generation (`state-transition-testing`), or security fuzzing of native binaries with coverage-guided fuzzers.

## Scope and boundaries

In scope: discovering properties, writing generators, shrinking behaviour, stateful/model-based tests, example budgets, and reproducing failures locally and in CI. Examples use Hypothesis (Python) and fast-check (TypeScript/JavaScript); the concepts apply to QuickCheck-family libraries generally.
Out of scope: coverage-guided fuzzing infrastructure, formal verification, and performance benchmarking.

## Preconditions

1. **Language and library already in use.** Check the lockfile for `hypothesis`, `fast-check`, `jqwik`, `proptest`, `FsCheck` and so on. Prefer the one present; adding a dependency needs the usual approval.
2. **Determinism of the code under test.** Hidden time, randomness, network or global state make properties flaky. Identify seams to inject clocks and random sources.
3. **The specification.** Docstrings, RFCs, domain rules, existing examples and bug reports. Properties come from the spec, not from reading the implementation.
4. **Runtime budget** of the test stage, so example counts can be set per environment.
5. **Existing example tests**, which often hide a property in a pattern repeated across several examples.

## Workflow

1. **Name the domain precisely.** Which inputs are valid? Write the generator for exactly that domain, including the awkward parts (empty, Unicode, negative, maximum sizes, duplicates). Decide separately whether invalid inputs need their own property ("rejects with a typed error, never crashes").
2. **Find candidate properties** using the patterns in Decision criteria and [references/property-patterns.md](references/property-patterns.md). Start with the cheapest strong ones: round-trip and oracle.
3. **Reject weak or circular properties.** A property that recomputes the expected output with the same algorithm proves nothing. A property that only checks "does not raise" is a smoke test; keep it but do not count it as a correctness property.
4. **Write generators by construction, not filtering.** Build valid values directly (generate a length then a list of that length; generate a sorted list by sorting) rather than generating anything and discarding with `assume`/`filter`/`fc.pre`. Heavy filtering slows tests and starves the search; libraries warn or fail when too many examples are rejected.
5. **Keep shrinking effective.** Compose generators from library combinators (`st.builds`, `st.composite`, `fc.record`, `.map`, `.chain`) so the library can shrink them. Avoid seeding your own random generator inside a strategy: those values cannot shrink and break reproducibility.
6. **Pin known failures as explicit examples** (`@example(...)` in Hypothesis; a separate example test or `examples` parameter in fast-check) so regressions stay covered regardless of the random search.
7. **Write stateful tests** for objects with operations: define a simple model, a set of commands with preconditions, and check after each command that the real system agrees with the model. See the stateful section in the reference.
8. **Set budgets per environment.** A small example count for local runs and pull requests, larger in nightly runs. Use settings profiles rather than editing tests.
9. **Make failures reproducible** (see Verification) and document the reproduction command in the test module or contributing guide.
10. **Triage each failure**: real bug, generator produced out-of-domain input (fix the generator, state the domain), or property was wrong (fix the property and record why). Never widen tolerances or add `assume` just to make a failure disappear without understanding it.

Minimal Hypothesis example (round-trip plus explicit regression example):

```python
from hypothesis import example, given, strategies as st

@given(st.dictionaries(st.text(), st.integers() | st.none()))
@example({"": None})
def test_codec_round_trip(d):
    assert decode(encode(d)) == d
```

Minimal fast-check example (oracle against a reference):

```ts
import fc from "fast-check";

test("fastSort agrees with reference sort", () => {
  fc.assert(
    fc.property(fc.array(fc.integer()), (xs) => {
      expect(fastSort([...xs])).toEqual([...xs].sort((a, b) => a - b));
    }),
  );
});
```

## Decision criteria

| Property pattern | Use when | Example | Watch out for |
|---|---|---|---|
| Round-trip | An inverse exists | `parse(print(x)) == x`, `decode(encode(x)) == x` | Lossy formats need normalisation on one side; state it |
| Invariant | Output must satisfy a rule regardless of input | Sorted output is ordered and a permutation of input; balance never negative | Checking only one half (ordered but not a permutation) |
| Oracle / reference | A slow, obviously correct version exists | Optimised search vs linear scan; new service vs legacy | Oracle sharing the same bug (same library, same author assumptions) |
| Model-based (stateful) | Sequences of operations matter | Cache vs dict; queue vs list; repository vs in-memory map | Model so complex it needs its own tests |
| Metamorphic | Exact output unknown but relations between outputs are | Adding a filter never increases results; scaling all prices scales total; permuting input does not change sum | Relations that are only approximately true (floating point) |
| Idempotence | Applying twice equals once | `normalise(normalise(x)) == normalise(x)`; retried request yields one record | Hidden state making second call differ legitimately |
| Commutativity / associativity | Order should not matter | Merging CRDT replicas; combining aggregates | Floating-point non-associativity |
| No-crash / typed error | Untrusted input | Parser returns value or a declared error, never an unhandled exception | Treating this as sufficient correctness evidence |

Choosing example counts and scope:

| Situation | Prefer | Avoid |
|---|---|---|
| Fast pure function | Library default or higher | Lowering counts to save milliseconds |
| Slow I/O-bound target | Fewer examples, property at the unit level with fakes | Hundreds of examples against a real database in PR CI |
| Nightly or pre-release | Larger example count via profile | A separate copy of the test |
| Flaky property | Find the nondeterminism | Retrying the test or derandomizing to hide it |

## Safety requirements

- Do not point generated inputs at shared or production systems (real APIs, payment sandboxes with rate limits, shared databases); generated sequences can create large volumes of data or trigger real side effects.
- Generators must not use real customer data as seeds or samples; use synthetic data.
- Do not commit the local example database (for Hypothesis, `.hypothesis/`) unless the project has deliberately decided to share it; it can grow and churn. Ensure it is git-ignored.
- Adding a new test dependency to a project that does not have one requires the project's normal dependency approval.

## Verification

1. **The property can fail.** Temporarily break the code (off-by-one, drop the last element, skip normalisation) and confirm the property fails and shrinks to a small, readable counterexample. Revert.
2. **Generator coverage.** Inspect samples: Hypothesis `strategy.example()` in a REPL or `--hypothesis-show-statistics` with pytest; fast-check `fc.sample(arb, 20)` and `fc.statistics(arb, classify)`. Confirm edge values (empty, zero, maximum, Unicode) actually appear and filters are not rejecting most inputs.
3. **Reproduction works.**
   - Hypothesis prints the falsifying example and, when the example is not reproducible from the database, a `@reproduce_failure(...)` decorator to paste temporarily. The local example database replays recent failures automatically. In CI, use a settings profile (for example `derandomize=True` for deterministic PR runs, or a fixed `--hypothesis-seed`) and print the seed in logs; confirm the reported example reproduces locally.
   - fast-check prints `seed` and `path` on failure; rerun with `fc.assert(prop, { seed, path })` (or with `endOnFailure` to stop at the first failure) and confirm the same counterexample appears. Log the seed in CI output.
4. **Run the tests** with the project's command and report actual pass/fail and example counts.

If the code cannot be broken safely in the current environment, state that the property's detection power is unverified.

## Expected output

1. For each unit under test: the domain, the chosen properties with their pattern, and why each is not circular.
2. Generator code, with any filtering justified.
3. Test code, including pinned regression examples and stateful machines where relevant.
4. Settings profiles for local, PR and nightly runs, and the reproduction procedure.
5. Evidence: deliberate-break results, generator statistics, test run output; outstanding items.

## Failure conditions

Stop and ask instead of guessing when:

- The specification is ambiguous for edge inputs (is an empty name valid, how are ties ordered), because the property encodes a decision.
- The only available oracle is the implementation itself or shares its core dependency.
- The code under test is nondeterministic and has no seam to control time or randomness.
- A discovered counterexample reveals behaviour that may be intentional; confirm before "fixing" code.
