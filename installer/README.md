# BILLY installer

A single-file CLI (`billy.py`) plus a shared metadata module (`skillmeta.py`). It uses only the Python 3.9+ standard library.

```bash
python3 billy --help            # from the repository root
python3 billy install <id> [--scope user|project] [--project-dir DIR] [--target DIR] [--dry-run] [--force] [--yes]
```

How it works:

1. Discovers `skills/*/*/SKILL.md` in the clone and parses the frontmatter strictly.
2. Builds a plan for each Skill: `install`, `update`, `up-to-date`, `conflict-modified` or `conflict-unmanaged`, and prints it.
3. Copies the files into `<target>/.billy/staging/` and verifies their SHA-256 hashes. If the old directory is BILLY-managed and unmodified, it is deleted. Otherwise it is moved to `.billy/backups/`. The staged copy is then moved into place.
4. Records the version, source path, source commit (read from `.git` without running git) and file hashes in `<target>/.billy/registry.json`.

It never runs Skill files, never touches directories it did not create unless you pass `--force`, needs no network access and sends no telemetry.
The full user documentation is in [../docs/installation.md](../docs/installation.md).
