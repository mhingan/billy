# contract-testing

Catch integration breakage between independently deployed services at build time: consumer-driven contracts (Pact as the example), provider schema checks, provider states, broker and `can-i-deploy` gating, and async message contracts - without turning contract tests into functional e2e tests.

- Entry point: [SKILL.md](SKILL.md)
- References: broker workflow, message contracts and schema registry compatibility
- Evals: [evals/evals.json](evals/evals.json)

Install only this Skill:

```bash
npx skills add OWNER/billy --skill contract-testing -a claude-code -g
# or, from a clone
python3 billy install contract-testing --scope user
```
