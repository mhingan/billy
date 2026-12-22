# llm-cost-latency-optimization

Measure LLM token usage, time to first token and tail latency per call site, then reduce cost and latency with prompt caching, context trimming, routing, batching, streaming and output limits - every output-changing step gated on evals.

- Entry point: [SKILL.md](SKILL.md)
- References: measurement definitions and lever notes
- Script: `scripts/cost_model.py` - read-only cost calculator; all prices come from your own input file (no built-in vendor prices)
- Assets: `assets/example-prices.illustrative.json`, `assets/example-requests.illustrative.csv` (invented numbers for format only)
- Evals: [evals/evals.json](evals/evals.json)

Install only this Skill:

```bash
npx skills add OWNER/billy --skill llm-cost-latency-optimization -a claude-code -g
# or, from a clone
python3 billy install llm-cost-latency-optimization --scope user
```
