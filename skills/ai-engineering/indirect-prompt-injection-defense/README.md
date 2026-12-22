# indirect-prompt-injection-defense

Threat-model LLM features that read untrusted content and bound the impact of a successful injection: privilege separation, gated side effects, taint tracking, safe output rendering, egress allowlists and canary-based injection testing. States residual risk honestly - no prompt-level defense is complete.

- Entry point: [SKILL.md](SKILL.md)
- References: threat model and controls, injection testing with benign canaries
- Evals: [evals/evals.json](evals/evals.json)

Install only this Skill:

```bash
npx skills add OWNER/billy --skill indirect-prompt-injection-defense -a claude-code -g
# or, from a clone
python3 billy install indirect-prompt-injection-defense --scope user
```
