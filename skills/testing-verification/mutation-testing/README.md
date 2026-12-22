# mutation-testing

Measure test-suite adequacy by mutating changed or high-risk code, triaging surviving and equivalent mutants, and keeping runtime bounded. Examples with mutmut, Stryker and PIT; the score is a guide to where to look, not a target.

- Entry point: [SKILL.md](SKILL.md)
- References: tool notes (scope controls, incremental modes, status vocabulary, suppression)
- Evals: [evals/evals.json](evals/evals.json)

Install only this Skill:

```bash
npx skills add OWNER/billy --skill mutation-testing -a claude-code -g
# or, from a clone
python3 billy install mutation-testing --scope user
```
