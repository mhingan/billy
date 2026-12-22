# acceptance-criteria-design

Write testable, implementation-free acceptance criteria for one requirement at a time: Given/When/Then scenarios, rule tables and checklists, with explicit negative paths, a partition audit and a leakage scan.

- Entry point: [SKILL.md](SKILL.md)
- Evals: [evals/evals.json](evals/evals.json)

Install only this Skill:

```bash
npx skills add OWNER/billy --skill acceptance-criteria-design -a claude-code -g
# or, from a clone
python3 billy install acceptance-criteria-design --scope user
```
