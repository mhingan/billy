# Security Policy

Skills are *trusted-code-adjacent*: their instructions steer an AI agent and their `scripts/`
may be executed by that agent. We treat malicious or unsafe instructions as security bugs.

## Reporting

Please **do not** open a public issue for vulnerabilities. Use GitHub's private vulnerability
reporting ("Security" tab -> "Report a vulnerability") on this repository. Include the affected
Skill or file, impact, and reproduction steps. We aim to acknowledge reports within 7 days.

## In scope

- Installer path traversal, symlink following, overwriting or deleting files it does not manage.
- Skill instructions that cause credential exposure, data exfiltration, destructive actions
  without approval, or that contain hidden/injected instructions.
- Bundled scripts that access the network, spawn processes or read credentials.

## Guarantees we design for

- The installer uses only the Python standard library, makes no network requests, collects no
  telemetry, needs no admin rights and never executes Skill content.
- Bundled scripts are standard-library only, read-only and offline, and are statically audited in CI
  (`scripts/security_audit.py`). They are never run on install.
- `curl | bash` installation is not supported.

See [docs/security-model.md](docs/security-model.md) for the full model.
