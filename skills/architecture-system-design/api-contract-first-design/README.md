# api-contract-first-design

Design APIs as reviewed OpenAPI, AsyncAPI or protobuf contracts before code: resource modeling, RFC 9457 error model, pagination, contract linting and CI breaking-change detection.

- Entry point: [SKILL.md](SKILL.md)
- References: contract conventions (problem details, cursors, headers), breaking-change rules
- Evals: [evals/evals.json](evals/evals.json)

Install only this Skill:

```bash
npx skills add OWNER/billy --skill api-contract-first-design -a claude-code -g
# or, from a clone
python3 billy install api-contract-first-design --scope user
```
