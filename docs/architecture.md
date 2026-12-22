# Architecture

## Goals that shape the design

1. A user can install **exactly one** Skill.
2. Opening this repository, or installing one Skill, must not put the rest of the catalogue into an agent's context.
3. One source of truth for metadata, with derived artifacts validated in CI.
4. Tooling runs on the Python standard library and never executes Skill content.

## Layout

```text
billy/
├── billy                    # entry point: python3 billy <command>
├── branding.json            # name, tagline, repository slug, logo (centralised branding)
├── installer/
│   ├── billy.py             # CLI: list/search/info/install/remove/update/validate/doctor
│   └── skillmeta.py         # strict frontmatter parser + discovery (shared by all tools)
├── skills/<category>/<id>/  # canonical, self-contained Skills
├── catalog/
│   ├── taxonomy.json        # SOURCE: categories and allowed statuses
│   ├── planned.json         # SOURCE: Skills not yet implemented
│   ├── manifest.json        # GENERATED from SKILL.md + planned.json
│   ├── quality-report.json  # GENERATED rubric results
│   └── context-report.json  # GENERATED token estimates
├── scripts/                 # validation, catalogue, audit, context, links, evals
├── templates/               # new-Skill template and authoring brief
├── tests/                   # unit + integration (stdlib unittest)
└── docs/
```

## Decisions

| # | Decision | Rationale |
|---|---|---|
| 1 | Skills live under `skills/`, never under `.claude/skills/` in this repo | Claude Code auto-discovers `.claude/skills`; the whole catalogue would load into every session opened here. The validator fails if `.claude/skills/*/SKILL.md` appears. |
| 2 | `skills/<category>/<id>/` two-level layout | The category comes from the path, so it is never duplicated in metadata. `npx skills` discovers catalogue-style nested directories. |
| 3 | Frontmatter uses only Agent Skills spec keys; BILLY data goes in `metadata` (string→string) | Portability. Other runtimes reject unknown top-level keys. Claude Code-only keys are allowed with a portability warning. |
| 4 | Strict YAML subset parser in `skillmeta.py` | No PyYAML dependency. Ambiguous YAML is rejected instead of guessed. When PyYAML is available, a test cross-checks it against our parser. |
| 5 | Planned Skills exist only in `catalog/planned.json` | No empty `SKILL.md` placeholders. The validator rejects an id that appears in both places. |
| 6 | Manifest is generated and checked with `build_catalog.py --check` in CI | Avoids a second source of truth. |
| 7 | Installer registry at `<skills-dir>/.billy/registry.json` with per-file SHA-256 | Detects local modifications and removes only managed files. The directory has no `SKILL.md`, so agents ignore it. |
| 8 | Copy, never symlink. Copy file contents only | No permission bits are carried over. Symlinks in the source are rejected, and symlinked destinations are refused. |
| 9 | Skill scripts: stdlib, read-only, offline, unit-tested | Deterministic, auditable, and safe for an agent to run on request. |
| 10 | Live evals are opt-in and billed to the user explicitly | Ordinary validation never needs credentials or network. |

## Data flow

```text
SKILL.md frontmatter ─┐
planned.json ─────────┼─> build_catalog.py ─> manifest.json, docs/catalog.md
taxonomy.json ────────┘
SKILL.md + files ─────> validate_skills.py ─> errors, warnings, quality-report.json
                        security_audit.py  ─> findings (never modifies)
                        estimate_context.py ─> context-report.json
installer/billy.py reads skills/ directly (it does not trust the manifest) and writes only
inside the chosen skills directory.
```
