# idempotency-engineering

Make retried and redelivered writes safe: idempotency keys (scope, fingerprint, TTL, stored outcome), dedup and inbox tables, unique constraints, transactional outbox, concurrent duplicate handling and replay testing - at-least-once delivery with exactly-once effects.

- Entry point: [SKILL.md](SKILL.md)
- References: key store, inbox, outbox and natural-idempotency patterns
- Evals: [evals/evals.json](evals/evals.json)

Install only this Skill:

```bash
npx skills add OWNER/billy --skill idempotency-engineering -a claude-code -g
# or, from a clone
python3 billy install idempotency-engineering --scope user
```
