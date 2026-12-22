# risk-based-test-design

Turn a change or system into a ranked risk register, map each risk to the cheapest test level that detects it, allocate depth by priority, and write down what is not tested, why, and who accepted it.

- Entry point: [SKILL.md](SKILL.md)
- References: risk prompt catalogue and scoring guide, test plan template
- Evals: [evals/evals.json](evals/evals.json)

Install only this Skill:

```bash
npx skills add OWNER/billy --skill risk-based-test-design -a claude-code -g
# or, from a clone
python3 billy install risk-based-test-design --scope user
```
