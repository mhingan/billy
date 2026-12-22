# sql-query-optimization

Diagnose slow SQL from execution plans (PostgreSQL and MySQL), design composite, covering and partial indexes, fix N+1, statistics and cardinality misestimates, and replace offset with keyset pagination - with before/after evidence.

- Entry point: [SKILL.md](SKILL.md)
- References: plan reading (PostgreSQL and MySQL), index design and keyset pagination
- Script: `scripts/explain_summary.py` - read-only summary of a saved PostgreSQL `EXPLAIN (FORMAT JSON)` plan: large seq scans, row misestimates, disk sorts/hashes, high-loop nested loops (never connects to a database)
- Evals: [evals/evals.json](evals/evals.json)

Install only this Skill:

```bash
npx skills add OWNER/billy --skill sql-query-optimization -a claude-code -g
# or, from a clone
python3 billy install sql-query-optimization --scope user
```
