# requirements-to-spec

Turn vague tickets and conversations into a testable spec: problem, goals and non-goals, actors, ID-tagged functional and non-functional requirements, open questions and traceability, with every item labelled confirmed, assumed or open.

- Entry point: [SKILL.md](SKILL.md)
- Asset: [assets/spec-template.md](assets/spec-template.md) - fill-in spec template
- Evals: [evals/evals.json](evals/evals.json)

Install only this Skill:

```bash
npx skills add OWNER/billy --skill requirements-to-spec -a claude-code -g
# or, from a clone
python3 billy install requirements-to-spec --scope user
```
