# dependency-graph-analysis

Extract module/package dependency graphs from source, find cycles and layering violations, measure fan-in, fan-out and instability, and plan minimal decoupling with a CI regression gate.

- Entry point: [SKILL.md](SKILL.md)
- References: coupling metrics and patterns
- Script: `scripts/import_graph.py` - read-only `ast`-based Python import graph; reports cycles (Tarjan SCC), `--layers`/`--forbid` violations and optional metrics (never imports the analysed code)
- Evals: [evals/evals.json](evals/evals.json)

Install only this Skill:

```bash
npx skills add OWNER/billy --skill dependency-graph-analysis -a claude-code -g
# or, from a clone
python3 billy install dependency-graph-analysis --scope user
```
