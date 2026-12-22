# Tool notes

Names and options below are from the tools' public documentation; option names change between major versions, so confirm against the version pinned in the project.

| Ecosystem | Tool | Docs | Scope controls | Incremental / changed code |
|---|---|---|---|---|
| Python | mutmut | https://mutmut.readthedocs.io | Paths to mutate, test command in config | Caches results between runs; scope to changed files by setting paths |
| Python | cosmic-ray | https://cosmic-ray.readthedocs.io | Module path, operators in config | Session database; re-run only pending work |
| JS / TS | StrykerJS | https://stryker-mutator.io | `mutate` globs, `coverageAnalysis`, `ignorePatterns` | `incremental` mode with an incremental results file |
| C# | Stryker.NET | https://stryker-mutator.io | Project and `mutate` filters | `--since` against a git ref |
| JVM | PIT | https://pitest.org | `targetClasses`, `targetTests`, `excludedMethods`, mutator groups | History files for incremental analysis |
| Rust | cargo-mutants | https://mutants.rs | Files/regex filters | Option to mutate only lines in a diff |

## Typical PR scoping recipe (any tool)

1. `git diff --name-only origin/main...HEAD -- 'src/**'` to list changed source files.
2. Pass them as the mutate scope (glob list, class list or path list).
3. Restrict tests to those covering the files (per-test coverage or explicit test targets).
4. Report survivors as PR comments or an artifact; fail only on survivors in changed lines if gating.

## Status vocabulary

| Status | Meaning | Counts as |
|---|---|---|
| Killed | At least one test failed | Detected |
| Survived | Tests ran and passed | Gap or equivalent |
| No coverage | No test executes the mutated code | Gap (coverage) |
| Timeout | Tests did not finish within the timeout factor | Usually detected; inspect if many |
| Compile / runtime error | Mutant invalid | Excluded from score in most tools |

## Suppression mechanisms

- Stryker: comments of the form `// Stryker disable next-line <mutator>: reason`.
- PIT: exclude classes/methods by configuration; some mutator groups can be turned off.
- mutmut: a `# pragma: no mutate` comment on the line.

Always include the reason in the comment or configuration.
