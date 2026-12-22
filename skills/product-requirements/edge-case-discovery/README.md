# edge-case-discovery

Find edge cases by method: sweep a fixed heuristic catalogue (boundaries, empty/null, unicode, time zones and DST, money rounding, locale, concurrency, retries, partial failure, permissions, scale, lifecycle) over one feature, verify against code, rank and map each case to a test, criterion or guard.

- Entry point: [SKILL.md](SKILL.md)
- Reference: [references/edge-case-heuristics.md](references/edge-case-heuristics.md) - heuristic catalogue
- Evals: [evals/evals.json](evals/evals.json)

Install only this Skill:

```bash
npx skills add OWNER/billy --skill edge-case-discovery -a claude-code -g
# or, from a clone
python3 billy install edge-case-discovery --scope user
```
