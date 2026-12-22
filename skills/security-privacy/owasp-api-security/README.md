# owasp-api-security

Review and test an API against the OWASP API Security Top 10 (2023 edition): per risk, what to search for in code, how to test with two identities, and fix patterns. Complements the planned `web-application-security` Skill, which covers browser-facing risks.

- Entry point: [SKILL.md](SKILL.md)
- Reference: per-risk review guide for API1-API10 (2023), linking the official OWASP entries
- Evals: [evals/evals.json](evals/evals.json)

Install only this Skill:

```bash
npx skills add OWNER/billy --skill owasp-api-security -a claude-code -g
# or, from a clone
python3 billy install owasp-api-security --scope user
```
