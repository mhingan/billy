# database-schema-evolution

Plan and verify zero-downtime relational schema changes: expand/contract sequencing, lock and rewrite risk, batched backfills and honest rollback limits.

- Entry point: [SKILL.md](SKILL.md)
- References: lock/rewrite matrix, expand/contract patterns
- Script: `scripts/lint_migration.py` - read-only heuristic linter for raw SQL migrations (never connects to a database)
- Evals: [evals/evals.json](evals/evals.json)

Install only this Skill:

```bash
npx skills add OWNER/billy --skill database-schema-evolution -a claude-code -g
# or, from a clone
python3 billy install database-schema-evolution --scope user
```
