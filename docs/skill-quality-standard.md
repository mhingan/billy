# Skill quality standard

A Skill is complete when it guides a real engineering workflow end to end and says how to prove
the result. A Markdown file on its own does not make a Skill complete.

## Hard requirements (enforced by `scripts/validate_skills.py`)

- `SKILL.md` with valid frontmatter in the strict subset: `name` (matches the directory, lowercase-hyphen, ≤ 64 characters), `description` (80–400 characters), `license`, and `metadata` with `title`, `version` (SemVer), `status`, `tags` and `tested-with`.
- These ten sections, in order and non-empty: Purpose · When to use · Scope and boundaries · Preconditions · Workflow · Decision criteria · Safety requirements · Verification · Expected output · Failure conditions.
- Body under 500 lines (warning above 300).
- `README.md`, and `evals/evals.json` with at least 3 scenarios whose regexes compile.
- Every relative link resolves and stays inside the Skill directory.
- No placeholder text (TODO, TBD, FIXME, lorem ipsum).
- Scripts: stdlib-only imports, a module docstring, and a unit test file at `tests/unit/test_skill_<id>.py`.
- No HIGH findings from `scripts/security_audit.py`.

## Rubric (evidence-based, `--report` writes `catalog/quality-report.json`)

Each criterion scores 0–2 from observable evidence. The score helps reviewers. It is not a gate, and it is not a substitute for review.

| Criterion | Evidence used |
|---|---|
| Specificity | Description length is in range, and word overlap with every other Skill's description is below 0.35 |
| Actionability | Number of numbered Workflow steps, and concrete commands or code |
| Scope clarity | A "Do not use for" statement that names neighbouring Skills |
| Workflow completeness | All sections present, with substantive failure conditions |
| Verification quality | At least 3 verification items that include commands or code |
| Safety | Requires approval or confirmation for risky actions, with substantive detail |
| Decision support | A decision table and a discussion of trade-offs |
| Context efficiency | Estimated body tokens ≤ 5000 (2 points at ≤ 3500 with a concise description) |
| Reference quality | Every reference is linked from SKILL.md and cites a primary source |
| Evaluability | At least 3 scenarios, including anti-pattern (`forbidden`) checks |
| Technical correctness | **Always 0 in the automated report.** It requires maintainer review |

## Review checklist (human)

- [ ] The procedure is correct for current versions, and version-specific claims are qualified.
- [ ] There is no generic advice. Each step changes what the agent does.
- [ ] Boundaries with neighbouring Skills are clear, with no duplicated workflows.
- [ ] Every destructive, privacy-sensitive or irreversible action requires explicit approval.
- [ ] Verification produces evidence a reviewer can check.
- [ ] References are original prose with links to primary sources, and nothing is copied verbatim.
- [ ] Scripts are deterministic, read-only and tested.

## Promotion to `stable`

1. A maintainer other than the author completes the human checklist.
2. A live eval run (`scripts/run_evals.py --live`) is attached to the PR, showing a non-negative with-Skill delta on every scenario. The transcripts are reviewed, not just the scores.
3. The Skill has been used on at least one real task, and that task is described in the PR.
