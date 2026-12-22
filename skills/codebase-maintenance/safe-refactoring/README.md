# safe-refactoring

Change code structure without changing behaviour: characterization and golden tests first, small green steps, IDE refactorings and codemods over hand edits, strangler fig and branch by abstraction for larger replacements, and refactor commits kept apart from behaviour changes.

- Entry point: [SKILL.md](SKILL.md)
- References: characterization tests and verification, incremental replacement patterns
- Evals: [evals/evals.json](evals/evals.json)

Install only this Skill:

```bash
npx skills add OWNER/billy --skill safe-refactoring -a claude-code -g
# or, from a clone
python3 billy install safe-refactoring --scope user
```
