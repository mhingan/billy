# gdpr-data-lifecycle

Engineer the personal data lifecycle: inventory, minimisation, retention enforcement, access/export/erasure requests across databases, backups, logs, analytics and processors, and pseudonymisation versus anonymisation. Engineering guidance, not legal advice: lawful bases and retention periods are recorded from human owners, never decided by the agent.

- Entry point: [SKILL.md](SKILL.md)
- Reference: DSAR pipeline and erasure across hard-to-delete locations
- Asset: [assets/data-inventory-template.md](assets/data-inventory-template.md)
- Evals: [evals/evals.json](evals/evals.json)

Install only this Skill:

```bash
npx skills add OWNER/billy --skill gdpr-data-lifecycle -a claude-code -g
# or, from a clone
python3 billy install gdpr-data-lifecycle --scope user
```
