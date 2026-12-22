# opentelemetry-instrumentation

Instrument services with OpenTelemetry so traces stay connected across HTTP and queues, metrics keep bounded cardinality, logs correlate, sampling is deliberate and telemetry carries no PII or secrets.

- Entry point: [SKILL.md](SKILL.md)
- References: span design and semantic conventions, context propagation and local Collector verification
- Evals: [evals/evals.json](evals/evals.json)

Install only this Skill:

```bash
npx skills add OWNER/billy --skill opentelemetry-instrumentation -a claude-code -g
# or, from a clone
python3 billy install opentelemetry-instrumentation --scope user
```
