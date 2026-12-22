# threat-modeling-stride

Run a scoped STRIDE threat model: data flow diagram with trust boundaries, threats per element, consistent risk rating, mitigations mapped to verifiable controls, and tracked work items.

- Entry point: [SKILL.md](SKILL.md)
- Reference: STRIDE per element, with prompt questions
- Asset: [assets/stride-worksheet.md](assets/stride-worksheet.md) - fill-in worksheet
- Evals: [evals/evals.json](evals/evals.json)

Install only this Skill:

```bash
npx skills add OWNER/billy --skill threat-modeling-stride -a claude-code -g
# or, from a clone
python3 billy install threat-modeling-stride --scope user
```
