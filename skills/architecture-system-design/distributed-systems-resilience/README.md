# distributed-systems-resilience

Design and verify behaviour under dependency failure: deadline budgets and propagation, jittered retries with budgets, circuit breakers, bulkheads, load shedding, failure-mode tables and fault-injection verification.

- Entry point: [SKILL.md](SKILL.md)
- References: failure scenario catalogue, failure-mode table template, retry amplification
- Evals: [evals/evals.json](evals/evals.json)

Install only this Skill:

```bash
npx skills add OWNER/billy --skill distributed-systems-resilience -a claude-code -g
# or, from a clone
python3 billy install distributed-systems-resilience --scope user
```
