# domain-modeling

Build a domain model inside one context from code and conversations: ubiquitous language, entities vs value objects, aggregates drawn around invariants, lifecycles and domain events, then validate it by walking concrete scenarios and mapping each invariant to its enforcement.

- Entry point: [SKILL.md](SKILL.md)
- Evals: [evals/evals.json](evals/evals.json)

Install only this Skill:

```bash
npx skills add OWNER/billy --skill domain-modeling -a claude-code -g
# or, from a clone
python3 billy install domain-modeling --scope user
```
