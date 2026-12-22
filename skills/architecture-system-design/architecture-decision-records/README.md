# architecture-decision-records

Decide when a technical decision deserves an ADR, write it MADR-style with real options and consequences, store it in the repo, manage the proposed/accepted/superseded lifecycle and keep supersession links consistent.

- Entry point: [SKILL.md](SKILL.md)
- Asset: [assets/adr-template.md](assets/adr-template.md) - MADR-style template
- Script: `scripts/lint_adrs.py` - read-only linter for an ADR directory (numbering gaps, duplicates, missing status, broken supersession and relative links)
- Evals: [evals/evals.json](evals/evals.json)

Install only this Skill:

```bash
npx skills add OWNER/billy --skill architecture-decision-records -a claude-code -g
# or, from a clone
python3 billy install architecture-decision-records --scope user
```
