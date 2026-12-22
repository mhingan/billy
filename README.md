<p align="center">
  <img src="assets/billy-logo.png" alt="BILLY - Build intelligently. Lower your bill." width="720">
</p>

<p align="center">
  <strong>A modular library of engineering Skills for AI coding agents.</strong><br>
  Install exactly the Skills you need, one at a time, and leave the rest out of your context.
</p>

---

BILLY is a curated collection of **Agent Skills** for serious software engineering work: schema
migrations, threat modeling, contract testing, OpenTelemetry instrumentation, prompt-injection
defense, safe refactoring and more. Every Skill is an ordered engineering workflow with decision
criteria, safety gates, verification steps and failure conditions. These are not role prompts.

- **Install one Skill, not the whole library.** Every Skill is a self-contained directory.
- **Low context overhead.** Only a Skill's short description sits in context. Its body loads when the Skill activates, and references load only when they are needed.
- **Verifiable.** Each Skill says how to prove its result is correct, and ships evaluation scenarios.
- **Safe by design.** The installer uses only the standard library. It works offline, sends no telemetry and never runs Skill content.
- **Portable.** Skills follow the open [Agent Skills specification](https://agentskills.io/specification). Claude Code is the tested target.

> **Status:** `0.1.0`. All 26 Skills are `experimental`. They pass static validation and the security audit, but no live
> with/without-Skill benchmark has been published yet.
> See [docs/skill-quality-standard.md](docs/skill-quality-standard.md) for what promotes a Skill to `stable`.

## Contributing

**Everyone is welcome to contribute.** Open a pull request with a new Skill, an improvement or a
fix. The maintainer reviews every PR and merges it when it meets the
[quality standard](docs/skill-quality-standard.md). Start with [CONTRIBUTING.md](CONTRIBUTING.md).
You can add a single Skill without learning the rest of the project.

## Quick start

Install one Skill with the [`skills` CLI](https://github.com/vercel-labs/skills) (requires Node.js 22.20 or later):

```bash
npx skills add OWNER/billy --skill database-schema-evolution -a claude-code -g
```

Or clone the repository and use the BILLY installer (requires Python 3.9 or later, no dependencies):

```bash
git clone https://github.com/OWNER/billy.git && cd billy
python3 billy list
python3 billy install database-schema-evolution            # user scope: ~/.claude/skills
```

Then start a new Claude Code session, or run `/reload-skills`. The Skill activates when your
request matches its description. You can also invoke it explicitly with `/database-schema-evolution`.

> Replace `OWNER` with the GitHub account that hosts the repository. It is set centrally in [`branding.json`](branding.json).

## Installation options

| Goal | Command |
|---|---|
| One Skill, user scope | `python3 billy install threat-modeling-stride` |
| One Skill, project scope | `python3 billy install threat-modeling-stride --scope project --project-dir ~/code/app` |
| A whole category | `python3 billy install --category security-privacy` |
| Everything (explicit opt-in) | `python3 billy install --all` |
| Preview only | add `--dry-run` |
| Update installed Skills | `python3 billy update` |
| Uninstall | `python3 billy remove threat-modeling-stride` |
| Health check | `python3 billy doctor` |
| Plain copy, no tooling | `cp -R skills/security-privacy/threat-modeling-stride ~/.claude/skills/` |
| `skills` CLI, one Skill | `npx skills add OWNER/billy --skill threat-modeling-stride -a claude-code -g` |
| `skills` CLI, list | `npx skills add OWNER/billy --list` |

The installer copies only the selected Skill directories. It never overwrites a locally modified or
unmanaged copy without `--force` and a confirmation, and it backs up the old copy first. It removes
only the files it installed, and it leaves your other Skills untouched. Details are in
[docs/installation.md](docs/installation.md).

## Catalogue

The 26 available Skills are listed below. 86 more are planned; see [ROADMAP.md](ROADMAP.md),
the generated [docs/catalog.md](docs/catalog.md), or run `python3 billy list --planned`.

| Category | Skills |
|---|---|
| Product Engineering & Requirements | `requirements-to-spec`, `acceptance-criteria-design`, `edge-case-discovery`, `domain-modeling` |
| Software Architecture & System Design | `architecture-decision-records`, `api-contract-first-design`, `dependency-graph-analysis`, `distributed-systems-resilience` |
| Backend, API & Data | `database-schema-evolution`, `sql-query-optimization`, `idempotency-engineering`, `multi-tenant-isolation` |
| Application Security & Privacy | `threat-modeling-stride`, `owasp-api-security`, `secrets-management`, `gdpr-data-lifecycle` |
| Advanced Testing & Verification | `risk-based-test-design`, `contract-testing`, `property-based-testing`, `mutation-testing` |
| DevOps & Release | `ci-pipeline-optimization` |
| SRE & Observability | `opentelemetry-instrumentation` |
| AI Engineering | `llm-cost-latency-optimization`, `indirect-prompt-injection-defense` |
| Codebase Maintenance | `legacy-codebase-discovery`, `safe-refactoring` |

Search and inspect from a clone:

```bash
python3 billy search postgres
python3 billy list --category testing-verification
python3 billy list --tag kubernetes
python3 billy info contract-testing
```

## Anatomy of a Skill

```text
skills/backend-api-data/database-schema-evolution/
├── SKILL.md         # frontmatter + workflow (the only file loaded on activation)
├── README.md        # human summary
├── references/      # specialist detail, read on demand
├── scripts/         # optional deterministic, read-only, stdlib-only helpers (tested)
├── assets/          # optional templates
└── evals/evals.json # evaluation scenarios
```

Every `SKILL.md` has the same sections: Purpose, When to use, Scope and boundaries,
Preconditions, Workflow, Decision criteria, Safety requirements, Verification, Expected output
and Failure conditions.

## Context cost

`python3 scripts/estimate_context.py` reports the estimated cost of each Skill. The always-loaded
metadata is roughly 70-80 tokens per installed Skill. A `SKILL.md` body averages about 2.5-3k
tokens and loads only when the Skill activates. These are character-based estimates, not billing
measurements. BILLY makes no claim about percentage savings; see
[docs/token-efficiency.md](docs/token-efficiency.md).

## Quality and security

```bash
python3 -m unittest discover -s tests -t .   # unit + installer integration tests
python3 scripts/validate_skills.py           # structure, metadata, links, rubric
python3 scripts/security_audit.py            # static audit, never executes code
python3 scripts/run_evals.py                 # list eval scenarios (live mode is opt-in and billed)
```

See [docs/architecture.md](docs/architecture.md), [docs/security-model.md](docs/security-model.md)
and [docs/compatibility.md](docs/compatibility.md).

## Documentation

[Architecture](docs/architecture.md) ·
[Installation](docs/installation.md) ·
[Authoring Skills](docs/authoring-skills.md) ·
[Quality standard](docs/skill-quality-standard.md) ·
[Security model](docs/security-model.md) ·
[Compatibility](docs/compatibility.md) ·
[Versioning](docs/versioning.md) ·
[Token efficiency](docs/token-efficiency.md) ·
[Naming review](docs/naming-review.md)

## License

[MIT](LICENSE). All Skill content is original. External standards are linked, not copied.
