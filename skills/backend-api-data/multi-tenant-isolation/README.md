# multi-tenant-isolation

Design and prove tenant isolation in shared SaaS systems: silo/pool/bridge models, tenant context propagation, PostgreSQL row-level security pitfalls, tenant-scoped caches, queues, search and storage, noisy-neighbour controls and cross-tenant leak tests.

- Entry point: [SKILL.md](SKILL.md)
- References: PostgreSQL RLS setup and pitfalls, cross-tenant leak test matrix
- Evals: [evals/evals.json](evals/evals.json)

Install only this Skill:

```bash
npx skills add OWNER/billy --skill multi-tenant-isolation -a claude-code -g
# or, from a clone
python3 billy install multi-tenant-isolation --scope user
```
