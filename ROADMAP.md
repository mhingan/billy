# Roadmap

The machine-readable roadmap is [`catalog/planned.json`](catalog/planned.json). The generated overview is in
[docs/catalog.md](docs/catalog.md), and `python3 billy list --planned` prints it. Planned Skills have no `SKILL.md` until
someone writes them properly.

## Milestones

### 0.1 (current): foundation
- 26 experimental Skills, the installer, validation, security audit, context report and eval harness.

### 0.2: evidence
- Publish the first live with/without-Skill eval runs and transcripts for all 26 Skills.
- Promote Skills to `stable` that pass review and show a non-negative delta.
- Verify and document the `npx skills` install against the published repository.

### 0.3: breadth where it matters
- Priority planned Skills: `webhook-reliability`, `authorization-policy-design`, `release-strategy-design`,
  `rollback-and-recovery-planning`, `production-incident-triage`, `rag-quality-evaluation`, `agent-tool-permission-design`,
  `dependency-upgrade-strategy`.
- The first technology specializations: `postgresql-locking-and-indexing`, `github-actions-security-hardening`,
  `kubernetes-workload-configuration`.

### Later
- Test portability with other Agent Skills runtimes, and record results in docs/compatibility.md before claiming support.
- Signed release tags and checksums for downloadable archives.

Want to help? Pick a planned Skill, open a *Skill proposal* issue, and follow [CONTRIBUTING.md](CONTRIBUTING.md).
