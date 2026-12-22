# Security model

## Threats

| Threat | Example | Control |
|---|---|---|
| Malicious or unsafe instructions | A Skill tells the agent to read `~/.ssh` or run `curl \| sh` | `security_audit.py` text rules (HIGH fails CI), human review, CODEOWNERS-style maintainer merge |
| Hidden instructions | Zero-width/bidi characters, instructions in HTML comments | Audit flags hidden characters and instruction-like HTML comments as HIGH |
| Exfiltration through rendering | Markdown image with a templated URL | `exfil-url` rule |
| Dangerous bundled scripts | Network calls, `subprocess`, `eval`, credential paths | AST audit of every `.py`, plus stdlib-only import check in the validator |
| Installer path traversal or symlink attack | Id `../x`, destination symlinked to `/etc` | Strict id regex, resolved-parent check, symlinks refused at source and destination |
| Overwriting user work | Reinstall over edited Skill | SHA-256 registry, `--force` + confirmation, backup before replacement |
| Over-broad uninstall | Deleting files a user added | Remove deletes only unmodified registered files |
| Supply chain | Compromised dependency or CI action | No runtime dependencies. GitHub Actions pinned to full commit SHAs, with `permissions: contents: read` |
| Remote execution at install | Post-install hooks | None exist. Files are copied as data, without permission bits |

## Guarantees

- Installing a Skill never executes it. Validation and auditing parse files and never execute them.
- No telemetry and no hidden network access. The only network-capable code path is `run_evals.py --live`, which requires three explicit opt-ins.
- No administrator privileges are required.
- BILLY never collects credentials. Live evals read `ANTHROPIC_API_KEY` from the environment and send it only to the API endpoint.

## Limits (honest)

- Static rules are heuristics. They can be evaded, and they produce false positives that maintainers accept with an inline `billy-audit: allow <rule>` marker justified in the PR.
- A Skill's instructions still influence a capable agent. Review a Skill before installing it, just as you would review a script.
- Skill scripts that an agent runs execute with your user's permissions. Use your agent's permission settings to control that.
