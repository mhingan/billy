# Authoring a Skill

You can add one Skill without understanding the rest of the project.

## 1. Pick an id

Choose from the roadmap (`python3 billy list --planned`) or propose a new one in an issue. Good ids name a capability, not a job title:
`webhook-reliability` is a good id, and `backend-developer` is not. Technology Skills must contain technology-specific knowledge.
Don't use them to repeat a generic Skill.

## 2. Create the directory

```bash
cp -R templates/skill skills/<category>/<skill-id>
```

Then:

1. Set `name: <skill-id>` and write the description. Describe what the Skill does and add "Use when ...", in 120–300 characters, plain ASCII, without `: ` (colon-space).
2. Fill in the ten sections. Use [the exemplar](../skills/backend-api-data/database-schema-evolution/SKILL.md) as the depth benchmark.
3. Move long specialist material to `references/` and link it from the workflow step that needs it.
4. Add at least 3 scenarios to `evals/evals.json`. At least one must test a safety or failure condition.
5. Optional: add a deterministic, read-only, stdlib-only script under `scripts/`, plus `tests/unit/test_skill_<id_with_underscores>.py`.
6. Remove the id from `catalog/planned.json` if it is listed there.

The full rules are in [templates/AUTHORING_BRIEF.md](../templates/AUTHORING_BRIEF.md). The quality bar is in
[skill-quality-standard.md](skill-quality-standard.md).

## 3. Check it

```bash
python3 scripts/validate_skills.py --skill <skill-id>
python3 scripts/security_audit.py skills/<category>/<skill-id>
python3 -m unittest discover -s tests -t .
python3 scripts/build_catalog.py && python3 scripts/validate_skills.py --report && python3 scripts/estimate_context.py --write
python3 billy install <skill-id> --target "$(mktemp -d)"     # proves it installs standalone
```

## 4. Writing guidance

- Write for a senior engineer who is in a hurry. Use imperative steps and concrete commands.
- Every step should change what the agent does. Cut any line that would apply to every task.
- Qualify version-specific facts ("PostgreSQL 12+").
- Don't make up statistics. Link primary sources and don't paste them.
- Safety: name each irreversible, destructive or privacy-sensitive action and require human approval for it.
- Failure conditions: tell the agent when to stop and ask instead of assuming.
