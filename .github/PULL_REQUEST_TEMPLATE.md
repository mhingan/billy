## What and why

<!-- Which Skill(s) or tooling does this change, and what problem does it solve? -->

## Type

- [ ] New Skill
- [ ] Skill improvement (version bumped per docs/versioning.md)
- [ ] Installer / tooling
- [ ] Docs

## Verification

<!-- How did you verify the guidance? Describe a real task you used it on, eval results, commands run. -->

- [ ] `python3 -m unittest discover -s tests -t .`
- [ ] `python3 scripts/validate_skills.py`
- [ ] `python3 scripts/security_audit.py` (any `billy-audit: allow` markers are justified below)
- [ ] `python3 scripts/check_links.py`
- [ ] Regenerated `catalog/*.json` and `docs/catalog.md`

## Checklist

- [ ] Content is original or properly licensed and attributed
- [ ] No unsupported claims (compatibility, quality, token savings)
- [ ] Destructive or sensitive actions require human approval in the Skill
