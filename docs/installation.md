# Installation

All methods install **individual** Skills. Nothing installs the full catalogue unless you ask for it explicitly.

## Targets

| Scope | Directory | Notes |
|---|---|---|
| user (default) | `~/.claude/skills/<id>/` | Available in all your projects |
| project | `<project>/.claude/skills/<id>/` | Commit it to share with your team |
| custom | `--target DIR` | Any Agent Skills-compatible directory (untested by us; see compatibility.md) |

When the same name exists in both, Claude Code prefers the personal (user) Skill over the project Skill.

## Option A: `skills` CLI

The [`skills`](https://github.com/vercel-labs/skills) CLI (Node.js 22.20 or later) discovers `skills/<category>/<id>/SKILL.md`.

```bash
npx skills add OWNER/billy --list                                          # see what is available
npx skills add OWNER/billy --skill database-schema-evolution -a claude-code -g   # one Skill, global
npx skills add OWNER/billy --skill threat-modeling-stride --skill owasp-api-security -a claude-code
npx skills remove database-schema-evolution -g
```

`-g` installs for your user. Without it, the CLI installs into the current project. The CLI is a third-party tool: check its
`--help` output for the current flags. BILLY's own installer does not depend on it.

## Option B: plain copy

```bash
git clone https://github.com/OWNER/billy.git
cp -R billy/skills/backend-api-data/database-schema-evolution ~/.claude/skills/
```

Each Skill directory is self-contained, so a plain copy is a complete install. You won't get update or modification tracking.

## Option C: BILLY installer

Python 3.9 or later, standard library only. Run it from a clone. The installer makes no network calls.

```bash
python3 billy list [--category C] [--tag T] [--status S] [--planned] [--json]
python3 billy search "database"
python3 billy info database-schema-evolution

python3 billy install database-schema-evolution                 # user scope
python3 billy install database-schema-evolution --scope project # cwd/.claude/skills
python3 billy install database-schema-evolution --scope project --project-dir ~/code/app
python3 billy install --category security-privacy
python3 billy install --all                                     # explicit whole-library opt-in
python3 billy install ... --dry-run                             # preview, change nothing

python3 billy update [ids...]        # refresh BILLY-managed Skills from this clone (git pull first)
python3 billy remove database-schema-evolution
python3 billy doctor                 # environment + installed state
python3 billy validate               # repository validation
```

### Overwrite and removal rules

| Situation | Behaviour |
|---|---|
| Not installed | Copied, and recorded in `<target>/.billy/registry.json` with SHA-256 hashes |
| Installed, unchanged, same as source | Nothing to do |
| Installed, unchanged, source is newer | Replaced (`update`) |
| Installed and locally modified | Skipped. `--force` plus confirmation (or `--yes`) moves the old copy to `.billy/backups/` first |
| Directory exists but BILLY did not install it | Treated like a local modification and never overwritten silently |
| Destination is a symlink, or the id is invalid | Refused |
| `remove` | Deletes only unmodified files BILLY installed. Modified and untracked files are kept unless you pass `--force`, which backs them up first |

Non-interactive shells never answer confirmations implicitly. Pass `--yes` to confirm.

The installer refuses `--scope project` when the project is the BILLY repository itself.

## After installing

Claude Code watches `~/.claude/skills` and `.claude/skills`. If a new Skill does not show up, run `/reload-skills` or start a new
session. Skills activate when your request matches their description, or when you invoke them with `/<skill-id>`.
