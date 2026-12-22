# property-based-testing

Find properties worth testing (round-trip, invariant, oracle and model-based, metamorphic, idempotence), write generators that shrink well, build stateful tests, and keep failures reproducible in CI. Examples in Hypothesis (Python) and fast-check (TypeScript).

- Entry point: [SKILL.md](SKILL.md)
- References: property patterns, generators, stateful testing and CI reproduction
- Evals: [evals/evals.json](evals/evals.json)

Install only this Skill:

```bash
npx skills add OWNER/billy --skill property-based-testing -a claude-code -g
# or, from a clone
python3 billy install property-based-testing --scope user
```
