# Compatibility

| Environment | Status | Evidence |
|---|---|---|
| Claude Code (user and project Skills directories) | **Supported target** | The installer writes the documented layout `~/.claude/skills/<id>/SKILL.md` and `.claude/skills/<id>/SKILL.md`. Covered by integration tests against temporary directories. |
| Agent Skills specification | **Followed** | Frontmatter uses only `name`, `description`, `license`, `metadata`. `name` matches the directory, and descriptions stay under 1024 characters. Enforced by `validate_skills.py`. |
| `skills` CLI (`npx skills`) | **Documented, not CI-tested** | The repository layout matches the CLI's documented catalogue discovery (`skills/<category>/<name>/SKILL.md`). Verify with `npx skills add OWNER/billy --list` after publishing. |
| Other agents (Codex, Cursor, Copilot, ...) | **Untested** | Skills are plain spec-compliant directories and `--target DIR` can install them anywhere. We make no compatibility claim until someone tests it and reports back. |

Python tooling: 3.9 or later, macOS, Linux and Windows (uses only `pathlib`, `shutil` and `os.replace`). CI runs on Ubuntu.

Skill `metadata.tested-with` lists only environments a maintainer has actually tried the Skill in.
