# secrets-management

Find, store, inject and rotate application secrets, prevent new leaks with scanning, and respond to leaked credentials in the right order: rotate first, clean up history later, if at all.

- Entry point: [SKILL.md](SKILL.md)
- Reference: leaked secret response runbook
- Script: `scripts/scan_secrets.py` - read-only regex and entropy scanner; prints file:line, rule and a redacted fingerprint, never the secret value
- Evals: [evals/evals.json](evals/evals.json)

Install only this Skill:

```bash
npx skills add OWNER/billy --skill secrets-management -a claude-code -g
# or, from a clone
python3 billy install secrets-management --scope user
```
