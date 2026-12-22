---
name: ci-pipeline-optimization
description: Make CI pipelines faster and more reliable by measuring the critical path and queue time first, then applying lockfile-keyed caching, sharding, affected-only builds and flaky-test quarantine without weakening token scopes or action pinning. Use when CI is slow, flaky or costly.
license: MIT
metadata:
  title: CI Pipeline Optimization
  version: "0.1.0"
  status: experimental
  tags: ci, github-actions, caching, build-performance, supply-chain, flaky-tests
  tested-with: claude-code
---

# CI Pipeline Optimization

## Purpose

Slow CI is usually blamed on the wrong thing. Teams add caching to a job that is not on the critical path, parallelise a suite whose real cost is runner queueing, or "fix" flakiness with blanket retries that hide real defects. Speed changes also tend to erode security: broad tokens because permissions errors are annoying, floating `@v4` tags because pinning is tedious, shared caches that untrusted pull requests can poison. This Skill measures where time actually goes, applies the change with the best expected return on that path, verifies the improvement with numbers, and treats supply-chain controls as constraints, not trade-offs.

## When to use

- Pull request feedback takes too long, or the main branch pipeline delays releases.
- CI minutes or runner costs are growing faster than the codebase.
- Builds fail intermittently and developers re-run jobs until green.
- Reviewing a workflow change that adds caching, matrices, sharding, path filters or retries.
- Auditing GitHub Actions workflows for pinning, permissions and injection hygiene.

Do not use for: making the test suite itself cheaper by pruning or restructuring tests (`test-suite-optimization`), reproducible or hermetic build design (`reproducible-build-engineering`), container image hardening (`container-image-hardening`), deployment strategy (`release-strategy-design`), or mutation-testing cost (`mutation-testing`).

## Scope and boundaries

In scope: measurement of pipeline time, critical-path analysis, caching, parallelism and sharding, affected-only execution, concurrency and cancellation, flaky test quarantine, runner sizing, and the security controls every optimisation must keep (least-privilege tokens, pinned actions, safe triggers, cache trust boundaries). Examples use GitHub Actions; the method applies to GitLab CI, CircleCI, Buildkite and Jenkins.
Out of scope: changing branch protection or required checks, buying runners, and modifying organisation-level CI settings; those need owner approval.

## Preconditions

Inspect before changing anything:

1. **Workflow files** (`.github/workflows/*.yml`, `.gitlab-ci.yml`, etc.), reusable workflows and composite actions they call.
2. **Recent run data.** For GitHub Actions: `gh run list --workflow <file> --limit 50 --json databaseId,conclusion,createdAt,updatedAt,event` and per-run job timings via `gh api repos/{owner}/{repo}/actions/runs/{run_id}/jobs` (fields `created_at`, `started_at`, `completed_at`, and step timings). Use the main branch and pull request runs separately.
3. **Build tooling and lockfiles**: package manager and lockfile, build system (Gradle, Bazel, Nx, Turborepo, Cargo), test runner and whether it supports sharding.
4. **Required checks** configured in branch protection; renaming or splitting jobs can silently drop a required check or block every PR.
5. **Trust model**: which workflows run on forks, which have secrets, which publish artifacts or deploy.
6. **Flake evidence**: re-run frequency, tests that fail then pass on the same commit.

## Workflow

1. **Measure a baseline.** From 20-50 recent runs, compute per workflow: median and p90 wall-clock, queue time (job `started_at - created_at`), per-job run time, and failure rate split into real failures and re-run-then-pass. Record the commit range used.
2. **Draw the critical path.** The longest chain of dependent jobs (`needs:`) determines wall-clock; jobs off that path only cost minutes, not latency. Within the critical-path jobs, rank steps by duration: setup and dependency install, build, test, artifact upload, container build.
3. **Classify the bottleneck** with Decision criteria and choose one change at a time.
4. **Caching keyed on lockfiles.** Cache dependency stores (not `node_modules` unless the tool recommends it) with a key that includes OS, tool version and the lockfile hash, for example `${{ runner.os }}-npm-${{ hashFiles('**/package-lock.json') }}`, and a restore-key prefix for partial hits. Prefer the setup action's built-in cache (`actions/setup-node` with `cache: npm`, `actions/setup-python` with `cache: pip`) where it fits. For build outputs use the build system's remote or local cache (Gradle build cache, Bazel remote cache, Nx/Turborepo caches) with content-addressed keys. Never key on the branch name alone or on timestamps.
5. **Parallelise the critical path.** Split independent jobs (lint, typecheck, unit, build) so they run concurrently; shard long test jobs with the runner's native sharding (`jest --shard=i/n`, Playwright `--shard=i/n`, `pytest-split` or `pytest-xdist` within a job) using timing data so shards are balanced. Merge results and coverage in a final job.
6. **Run only what is affected.** Use path filters for workflows that are clearly independent (docs-only changes), and graph-aware tools (Nx affected, Turborepo filters, Bazel query, Gradle configuration) for monorepos. Keep a full run on the main branch or on a schedule so affected-detection bugs cannot hide breakage. Required checks must still report on every PR; use a lightweight always-run job that aggregates results rather than skipping a required job entirely.
7. **Cancel superseded runs** with a `concurrency` group per ref and `cancel-in-progress: true` for pull requests; do not cancel in-progress deploy or release workflows.
8. **Quarantine flaky tests** with a visible, owned process: detect (same commit, fail then pass), move to a quarantine suite that still runs and reports but does not block, open an issue with an owner and deadline, and fix or delete. Limit automatic retries to the quarantined set or to known infrastructure errors, and report retried passes. See [references/flaky-quarantine.md](references/flaky-quarantine.md).
9. **Tune timeouts and runner size.** Set `timeout-minutes` on every job from observed p99 plus margin. Larger runners help CPU-bound compile and test steps; they do not help queueing or network-bound steps.
10. **Hold the security line while changing anything** (details in [references/security-controls.md](references/security-controls.md)):
    - top-level `permissions:` set to the minimum (often `contents: read`), elevated per job only where needed;
    - third-party actions pinned to full commit SHAs with a version comment, updated by Dependabot or Renovate;
    - no `pull_request_target` workflows that check out or execute PR code; untrusted event data passed to scripts via `env:`, never interpolated into `run:`;
    - caches written by untrusted PR code never restored into release or deploy jobs.
11. **Audit workflows** with the bundled heuristic checker: `python3 scripts/gha_audit.py <repo-root-or-workflow-file>` (stdlib only, read-only, line-based YAML parsing; confirm each finding in context).
12. **Re-measure** with the same method and compare against the baseline before proposing the next change.

## Decision criteria

| Observed bottleneck | Prefer | Avoid |
|---|---|---|
| Queue time dominates | Fewer, larger jobs; runner capacity or concurrency limits; cancel superseded runs | Splitting into more jobs (more queueing) |
| Dependency install dominates | Lockfile-keyed dependency cache, setup-action cache | Caching without a lockfile key; caching `node_modules` across OS or tool versions |
| Compile/build dominates | Build-system cache (remote or local), incremental builds, larger runner | Committing build outputs |
| One long test job on critical path | Timing-balanced sharding, parallel workers | Shards split by file count; more shards than the runner pool can start |
| Monorepo, most changes touch one package | Affected-only execution plus periodic full runs | Path filters that skip required checks |
| Intermittent failures | Quarantine with owner and deadline, fix root cause | Global `retry: 3` on all tests |
| Many redundant runs per PR | `concurrency` with `cancel-in-progress` | Cancelling deploy workflows |
| Docker build dominates | Layer ordering, BuildKit cache export to a registry or the Actions cache | Disabling image scanning to save time |

Security is a constraint, not a lever:

| Tempting speed-up | Why not | Safe alternative |
|---|---|---|
| `permissions: write-all` to stop permission errors | Any compromised step gets repo write | Grant the one missing scope on the one job |
| Floating tags (`@v4`, `@main`) to avoid pin churn | Tag can be moved to malicious code | SHA pin plus automated update PRs |
| `pull_request_target` to get secrets in fork PRs | Runs PR code with secrets if it checks out the head | Split: untrusted `pull_request` build, trusted `workflow_run` for privileged steps that never execute PR code |
| Sharing one cache across all workflows | PR-written cache poisons release builds | Separate cache keys or scopes for release jobs |

## Safety requirements

- Changing required status checks, branch protection, runner groups, organisation secrets or billing needs explicit owner approval.
- Never print secrets, tokens or cache contents that may include credentials in logs while debugging; do not add `set -x` around steps that use secrets.
- Do not broaden `permissions`, unpin actions, add `pull_request_target`, or disable security scans (SAST, dependency review, image scans) as part of an optimisation. If a security control is the bottleneck, report it and propose a scoped alternative for approval.
- Do not trigger workflows that deploy or publish to measure performance; use non-deploying workflows or dry-run inputs.
- Quarantine is not deletion: quarantined tests keep running and keep an owner.

## Verification

1. Baseline and after numbers from the same number of comparable runs: median and p90 wall-clock, queue time, critical-path duration, failure and re-run rates. Do not claim an improvement from a single run.
2. Cache effectiveness: cache-hit logs on a second run with an unchanged lockfile, a miss and fresh save when the lockfile changes, and the restored step's duration.
3. Sharding: per-shard durations within a reasonable spread; merged test count equals the unsharded count (no lost tests).
4. Affected-only: a PR touching one package runs that package and its dependents; a change to a shared root file triggers the full set; required checks still report on a docs-only PR.
5. Security: `python3 scripts/gha_audit.py .` shows no new findings compared with the base branch; the diff shows no broadened permissions or unpinned actions.
6. If no run history or CI access is available, say so, give the expected effect as a hypothesis, and list the measurements to take after merge.

## Expected output

1. Baseline table and critical-path description, with data source and commit range.
2. Ranked list of changes with the bottleneck each addresses and expected effect stated as a hypothesis.
3. Workflow diffs for the changes made.
4. Security control check: audit output before and after; any control not met and the proposed scoped fix.
5. Flaky test list with quarantine status and owners.
6. After measurements or, if not yet available, the exact measurement plan.

## Failure conditions

Stop and ask instead of guessing when:

- No run history is accessible and the bottleneck cannot be identified from workflow structure alone.
- The only identified speed-up requires weakening a security control or changing required checks.
- Workflows deploy, publish or touch production resources, and measuring them would trigger that.
- Affected-only detection would rely on a dependency graph that the build tool cannot produce reliably.
- Flaky tests belong to teams that cannot be identified to own the quarantine.
