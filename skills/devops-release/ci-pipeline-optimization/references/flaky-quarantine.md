# Flaky test quarantine

## Detect

- Same commit, same job: fail then pass on re-run. This is the only definition that does not need judgement.
- Sources: CI re-run history, test-report artifacts (JUnit XML) aggregated over runs, test runner flake reporting (for example Playwright marks tests that passed on retry as flaky).
- Track per test: failure count, total runs, first seen, last seen, failure signatures.

## Quarantine

1. Move or tag the test (a `quarantine` marker, tag or separate list file read by the runner) so it runs in a non-blocking job.
2. The non-blocking job still runs on every PR and main build and publishes results; do not skip it.
3. Open an issue per test with owner, failure signature and a deadline. Unowned quarantine entries are a defect in the process.
4. Cap the quarantine size; if it grows, stop adding and escalate.

## Exit

- Fixed: return to the blocking suite after a number of consecutive green runs agreed by the team.
- Deleted: if the behaviour is covered elsewhere or the test is not valuable, delete with a note.
- Never leave a test in quarantine indefinitely; it silently stops protecting anything.

## Common root causes

| Symptom | Likely cause | Fix direction |
|---|---|---|
| Fails only in parallel or sharded runs | Shared state, port, file or database rows between tests | Isolate fixtures; unique names per worker |
| Fails near midnight or month end | Real clock and time zone | Inject clock |
| Fails after a specific other test | Order dependence, leaked globals | Randomise order locally to reproduce; reset state |
| Timeout on CI only | Fixed sleeps, slower runners | Wait on conditions, not durations |
| Network errors | Real external calls | Stub or record; keep one contract test |

## Retries

Automatic retries are acceptable only when scoped (quarantined tests, known infrastructure errors such as runner provisioning) and reported. A blanket retry on the blocking suite converts real intermittent bugs, including race conditions in production code, into green builds.
