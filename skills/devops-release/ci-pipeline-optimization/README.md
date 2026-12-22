# ci-pipeline-optimization

Speed up and stabilise CI by measuring first (critical path, queue versus run time), then applying lockfile-keyed caching, sharding, affected-only builds and flaky-test quarantine - while keeping least-privilege tokens, SHA-pinned actions and safe triggers intact.

- Entry point: [SKILL.md](SKILL.md)
- References: security controls that must not be traded for speed, flaky test quarantine
- Script: `scripts/gha_audit.py` - read-only, stdlib-only heuristic audit of `.github/workflows/*.yml` (unpinned actions, missing `permissions:`, `pull_request_target`, missing `timeout-minutes`, `github.event.*` in `run:`)
- Evals: [evals/evals.json](evals/evals.json)

Install only this Skill:

```bash
npx skills add OWNER/billy --skill ci-pipeline-optimization -a claude-code -g
# or, from a clone
python3 billy install ci-pipeline-optimization --scope user
```
