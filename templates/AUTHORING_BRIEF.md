# Skill authoring brief (for contributors and agents)

Reference implementation: `skills/backend-api-data/database-schema-evolution/` - match its depth, tone and layout.

## Layout (per Skill, self-contained)

```
skills/<category>/<skill-id>/
  SKILL.md            required
  README.md           required, short human summary (see exemplar)
  references/*.md     optional, only if substantive; linked from SKILL.md with relative links
  scripts/*.py        optional; Python 3.9+ stdlib only, deterministic, read-only, no network, no subprocess
  assets/*            optional templates
  evals/evals.json    required, >= 3 scenarios
```

Nothing in a Skill may reference files outside its own directory (other Skills may be mentioned by name only, in backticks).

## Frontmatter (exact keys; only these are allowed)

```yaml
---
name: <skill-id>                 # == directory name, lowercase-hyphen
description: <one sentence what + "Use when ..."; 120-300 chars; no quotes/colons-with-space issues; plain ASCII>
license: MIT
metadata:
  title: <Title Case Name>
  version: "0.1.0"
  status: experimental
  tags: <comma-separated, 3-7 lowercase tags>
  tested-with: claude-code
---
```

The frontmatter parser is a strict YAML subset: `key: value` scalars plus the one-level `metadata:` map. No lists, no multi-line strings. If the description contains `: ` (colon-space) or starts with a quote, rewrite it.

## Required `##` sections in SKILL.md, in this order, exact titles

1. `## Purpose`
2. `## When to use` (activation triggers + explicit "Do not use for" naming neighbouring Skills)
3. `## Scope and boundaries`
4. `## Preconditions` (what to inspect first)
5. `## Workflow` (ordered, concrete steps)
6. `## Decision criteria` (trade-offs, ideally a table)
7. `## Safety requirements` (destructive/privacy/security actions needing human approval)
8. `## Verification` (concrete evidence: commands, tests, queries, observable properties; say what to do if it cannot be run)
9. `## Expected output` (deliverable structure)
10. `## Failure conditions` (when to stop and ask)

Rules: SKILL.md 120-300 lines, no filler ("follow best practices", "write clean code"), no fabricated statistics, no claims about tools/versions you are unsure of (qualify version-specific facts), original prose (link primary sources, never paste them). No TODO/TBD/placeholder text.

## evals/evals.json

```json
{"skill": "<id>", "scenarios": [
  {"id": "kebab-id", "prompt": "realistic user request",
   "expected": [{"check": "what a good answer does", "pattern": "case-insensitive python regex"}],
   "forbidden": [{"check": "anti-pattern", "pattern": "regex"}]}
]}
```
At least 3 scenarios, at least one testing a safety/failure condition. Patterns must be valid Python regexes, broad enough to match a correct answer phrased differently.

## Scripts

Only when a deterministic helper genuinely helps. Must: have a module docstring with usage, expose pure functions, print findings, exit non-zero on findings, never write outside stdout, never call network/subprocess/eval/exec. Each script needs a stdlib `unittest` file at `tests/unit/test_skill_<id_with_underscores>.py` loading the script by path (see the exemplar test). Run `python3 -m unittest discover -s tests -t .` from the repo root.
