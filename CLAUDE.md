# Working on this repository with Claude Code

This repository is the *source* of a Skills catalogue. It intentionally has no `.claude/skills/`
directory: opening the repo must not load the catalogue into every session.

- Canonical Skills live in `skills/<category>/<skill-id>/`. Frontmatter in `SKILL.md` is the source of truth.
- Planned Skills live only in `catalog/planned.json`. Never create empty `SKILL.md` files for them.
- `catalog/manifest.json`, `catalog/quality-report.json`, `catalog/context-report.json` and `docs/catalog.md` are generated:
  run `python3 scripts/build_catalog.py`, `python3 scripts/validate_skills.py --report`, `python3 scripts/estimate_context.py --write`.
- Before finishing a change run: `python3 -m unittest discover -s tests -t .`, `python3 scripts/validate_skills.py`,
  `python3 scripts/security_audit.py`, `python3 scripts/check_links.py`, `python3 scripts/build_catalog.py --check`.
- Never execute scripts bundled inside a Skill except through their unit tests.
- Authoring rules: `docs/authoring-skills.md` and `templates/AUTHORING_BRIEF.md`.
