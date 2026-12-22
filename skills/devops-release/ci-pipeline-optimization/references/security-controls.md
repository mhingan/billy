# Security controls that optimisation must preserve

Primary source: GitHub's "Security hardening for GitHub Actions" documentation (https://docs.github.com/actions/security-for-github-actions). Behaviour of token defaults depends on repository and organisation settings; check them rather than assuming.

## Least-privilege token

```yaml
permissions:
  contents: read          # top level: default for every job

jobs:
  release:
    permissions:
      contents: write     # only this job can push tags
      id-token: write     # only if it uses OIDC to a cloud provider
```

Any scope not listed is set to none once `permissions:` is present. Prefer OIDC federation over long-lived cloud keys stored as secrets.

## Pinned actions

```yaml
- uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11 # v4.1.1
```

- Pin to the full 40-character SHA; short SHAs and tags are not immutable references.
- Keep the version comment so update bots and reviewers can read it.
- Let Dependabot (`package-ecosystem: github-actions`) or Renovate propose SHA bumps.
- Verify the SHA belongs to the upstream repository, not a fork.
- Docker actions: pin images by digest (`@sha256:...`).
- The SHA above is illustrative; resolve the real one for the version you intend.

## Script injection

Untrusted values include PR titles and bodies, branch names, commit messages, issue and comment text, and most `github.event.*` fields. Never interpolate them into scripts:

```yaml
# unsafe: the expression is expanded before the shell runs
- run: echo "${{ github.event.pull_request.title }}"

# safe: value arrives as data in an environment variable
- env:
    TITLE: ${{ github.event.pull_request.title }}
  run: echo "$TITLE"
```

## Untrusted triggers

| Trigger | Runs code from | Has secrets / write token | Rule |
|---|---|---|---|
| `pull_request` from fork | PR head | No (read-only token, no secrets by default) | Safe default for building PRs |
| `pull_request_target` | Base branch workflow | Yes | Never check out and run PR head code; label-gating is not sufficient on its own |
| `workflow_run` | Default branch workflow | Yes | Treat downloaded artifacts from the triggering run as untrusted input |

## Cache trust boundaries

- Caches are scoped by branch; PRs can read caches from the base branch, and a PR's own writes are visible to that PR's ref.
- Release and deploy jobs should use cache keys or restore keys that PR workflows cannot write, or build without cache.
- Never cache directories that contain credentials (`~/.npmrc` with tokens, `~/.docker/config.json`).

## Timeouts

Set `timeout-minutes` per job from observed p99 plus margin. Without it, a hung job runs until the platform's maximum job duration, consuming runner capacity and delaying queued work.
