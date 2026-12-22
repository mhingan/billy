# legacy-codebase-discovery

Read-only reconnaissance of an unfamiliar or legacy codebase: build and run paths, entry points, dependencies, churn x complexity hotspots, dead-code candidates, test coverage map and implicit contracts, delivered as a system map where every claim has evidence and a confidence level.

- Entry point: [SKILL.md](SKILL.md)
- References: discovery techniques (entry-point search patterns, hotspot commands, usage checklist, system map template)
- Script: `scripts/repo_inventory.py` - read-only inventory of files, lines, manifests, CI configs, largest files and tests (skips .git, node_modules, virtualenvs; no subprocess, no git)
- Evals: [evals/evals.json](evals/evals.json)

Install only this Skill:

```bash
npx skills add OWNER/billy --skill legacy-codebase-discovery -a claude-code -g
# or, from a clone
python3 billy install legacy-codebase-discovery --scope user
```
