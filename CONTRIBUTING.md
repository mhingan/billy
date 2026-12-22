# Contributing to BILLY

Everyone is welcome to contribute: new Skills, improvements to existing ones, fixes to the installer or the docs.
Pull requests are reviewed by the maintainer and merged when they meet the quality standard. A request for
changes is a normal part of review, not a rejection.

## Ground rules

- Quality over quantity. One complete, verified Skill beats five shallow ones.
- Original content only. Link primary sources instead of copying them, and never paste third-party Skills or docs whose licence you have not checked.
- No generic role Skills (`developer`, `qa`) and no placeholder Skills.
- Do not add runtime dependencies to the installer or the scripts.
- Be honest. Don't claim compatibility, quality or token savings that you have not measured.

## Workflow

1. Open an issue with the *Skill proposal* template, or comment on an existing one, so we avoid duplicate work.
2. Fork, create a branch, and follow [docs/authoring-skills.md](docs/authoring-skills.md).
3. Run the checks locally:
   ```bash
   python3 -m unittest discover -s tests -t .
   python3 scripts/validate_skills.py
   python3 scripts/security_audit.py
   python3 scripts/check_links.py
   python3 scripts/build_catalog.py && python3 scripts/validate_skills.py --report && python3 scripts/estimate_context.py --write
   ```
4. Commit the regenerated `catalog/*.json` and `docs/catalog.md`. CI fails if they are stale.
5. Open a PR using the template. Describe how you verified the Skill's guidance on a real task.

## Contribution checklist for a new Skill

- [ ] `skills/<category>/<id>/` with `SKILL.md`, `README.md`, `evals/evals.json`
- [ ] Description: 120–300 characters, says what the Skill does and when to use it
- [ ] All ten sections present and substantive
- [ ] Safety section requires approval for destructive or sensitive actions
- [ ] Verification gives concrete evidence (commands, tests, queries)
- [ ] At least 3 eval scenarios, one of them a safety or failure case
- [ ] Scripts (if any) are stdlib-only, read-only and unit-tested
- [ ] Id removed from `catalog/planned.json`, and generated files rebuilt
- [ ] `metadata.version` bumped for changes to an existing Skill ([docs/versioning.md](docs/versioning.md))

By contributing you agree that your contribution is licensed under the [MIT License](LICENSE) and you agree to follow the
[Code of Conduct](CODE_OF_CONDUCT.md).
