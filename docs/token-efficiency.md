# Token and context efficiency

## How Skills consume context (Claude Code)

1. **Listing:** the `name` and `description` of every installed, model-invocable Skill go into context so the agent can decide when to use one. This cost is paid on every request.
2. **Activation:** the `SKILL.md` body loads only when the Skill is invoked.
3. **References/scripts:** loaded or run only when the workflow points to them.

So the cost that matters most is **how many Skills you install** and **how long their descriptions are**. BILLY addresses both:

- Install individual Skills instead of the whole library.
- Descriptions are capped at 400 characters, and the validator warns above 300.
- `SKILL.md` bodies are kept under ~5k estimated tokens (the spec's guidance). Detail goes to `references/`.
- There is no router Skill, no catalogue in `CLAUDE.md`, and no `.claude/skills/` in this repository.
- `disable-model-invocation: true` (Claude Code) removes a Skill's description from context entirely, making it manual-only (`/skill-id`). BILLY Skills are model-invocable by default. You can add the key to a local copy of a Skill you only want to trigger by hand.

## Measuring

```bash
python3 scripts/estimate_context.py          # per-Skill table and totals
python3 scripts/estimate_context.py --write  # catalog/context-report.json
```

### Method and limits

- Tokens are estimated as `ceil(characters / 4)`. Real tokenizers differ by model, language, code density and formatting, and errors of ±25% or more are normal.
- Listing cost adds a small fixed per-Skill overhead for formatting. The real format is internal to each agent runtime.
- These numbers are **not** billing measurements. BILLY does not claim any percentage reduction in API cost. A claim like that would need a reproducible benchmark comparing equivalent tasks, which we have not published.
