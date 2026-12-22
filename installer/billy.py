"""BILLY installer: install individual engineering Skills into Claude Code (or any Skills directory).

Standard library only. No network access, no telemetry, never executes Skill content.
Run `python3 billy --help` from a clone of the repository.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from skillmeta import (  # noqa: E402
    NAME_RE, discover_skills, find_repo_root, iter_skill_files, load_branding, load_json,
)

REGISTRY_DIR = ".billy"
REGISTRY_FILE = "registry.json"
INSTALLABLE_STATUSES = {"experimental", "stable", "deprecated"}


class BillyError(Exception):
    pass


# ---------------------------------------------------------------- utilities

def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def now_stamp() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def confirm(question: str, assume_yes: bool) -> bool:
    if assume_yes:
        return True
    if not sys.stdin.isatty():
        return False
    return input(f"{question} [y/N] ").strip().lower() in ("y", "yes")


def git_commit(root: Path) -> str | None:
    """Read the current commit from .git without running git."""
    git = root / ".git"
    try:
        head = (git / "HEAD").read_text().strip()
        if not head.startswith("ref: "):
            return head
        ref = head[5:]
        ref_file = git / ref
        if ref_file.is_file():
            return ref_file.read_text().strip()
        packed = git / "packed-refs"
        if packed.is_file():
            for line in packed.read_text().splitlines():
                if line.endswith(" " + ref):
                    return line.split(" ", 1)[0]
    except OSError:
        pass
    return None


def safe_child(base: Path, name: str) -> Path:
    """base/name, guaranteed to be a direct, non-symlink child of base."""
    if not NAME_RE.match(name):
        raise BillyError(f"invalid skill id: {name!r}")
    child = base / name
    if child.is_symlink():
        raise BillyError(f"refusing to touch symlinked path: {child}")
    if child.resolve().parent != base.resolve():
        raise BillyError(f"path escapes target directory: {child}")
    return child


def tree_hashes(directory: Path) -> dict:
    """Hashes of every regular file below directory (symlinks reported as such)."""
    out = {}
    for p in sorted(directory.rglob("*")):
        rel = p.relative_to(directory).as_posix()
        if p.is_symlink():
            out[rel] = "symlink"
        elif p.is_file():
            out[rel] = sha256(p)
    return out


def read_registry(target: Path) -> dict:
    path = target / REGISTRY_DIR / REGISTRY_FILE
    if not path.is_file():
        return {"format": 1, "skills": {}}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise BillyError(f"corrupt registry {path}: {exc}") from exc
    data.setdefault("skills", {})
    return data


# ---------------------------------------------------------------- context

class Context:
    def __init__(self, source: Path, target: Path, scope: str):
        self.source = source
        self.target = target
        self.scope = scope
        self.branding = load_branding(source)
        self.skills = {s.id: s for s in discover_skills(source)}
        planned = load_json(source / "catalog" / "planned.json")["skills"]
        self.planned = {p["id"]: p for p in planned}

    # registry -------------------------------------------------------------
    @property
    def registry_path(self) -> Path:
        return self.target / REGISTRY_DIR / REGISTRY_FILE

    def load_registry(self) -> dict:
        return read_registry(self.target)

    def save_registry(self, data: dict) -> None:
        self.registry_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.registry_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        os.replace(tmp, self.registry_path)

    # selection ------------------------------------------------------------
    def resolve(self, ids, category=None, all_=False):
        if all_:
            return sorted(self.skills)
        chosen = list(ids or [])
        if category:
            in_cat = sorted(s.id for s in self.skills.values() if s.category == category)
            if not in_cat:
                raise BillyError(f"no installable skills in category {category!r}")
            chosen += in_cat
        if not chosen:
            raise BillyError("name at least one skill, or use --category / --all")
        for sid in chosen:
            if sid in self.planned:
                raise BillyError(f"{sid} is planned and not available yet (see ROADMAP.md)")
            if sid not in self.skills:
                raise BillyError(f"unknown skill {sid!r}; try `billy search {sid}`")
            if self.skills[sid].errors:
                raise BillyError(f"{sid} has invalid metadata: {self.skills[sid].errors}")
            if self.skills[sid].status not in INSTALLABLE_STATUSES:
                raise BillyError(f"{sid} has status {self.skills[sid].status!r} and is not installable")
        return list(dict.fromkeys(chosen))


# ---------------------------------------------------------------- planning

def plan_install(ctx: Context, sid: str, registry: dict) -> dict:
    skill = ctx.skills[sid]
    source_files = {rel: sha256(p) for rel, p in iter_skill_files(skill.path)}
    dest = safe_child(ctx.target, sid)
    entry = registry["skills"].get(sid)
    plan = {"id": sid, "dest": dest, "source_files": source_files, "version": skill.version}
    if not dest.exists():
        plan["action"] = "install"
        return plan
    current = tree_hashes(dest)
    if entry is None:
        plan["action"] = "conflict-unmanaged"
    elif current != entry["files"]:
        plan["action"] = "conflict-modified"
        plan["changed"] = sorted(k for k in set(current) | set(entry["files"])
                                 if current.get(k) != entry["files"].get(k))
    elif current == source_files:
        plan["action"] = "up-to-date"
    else:
        plan["action"] = "update"
    plan["from_version"] = (entry or {}).get("version")
    return plan


def describe(plan: dict) -> str:
    a, sid = plan["action"], plan["id"]
    n = len(plan["source_files"])
    if a == "install":
        return f"+ install  {sid} {plan['version']} -> {plan['dest']} ({n} files)"
    if a == "update":
        return f"~ update   {sid} {plan.get('from_version')} -> {plan['version']} ({n} files)"
    if a == "up-to-date":
        return f"= current  {sid} {plan['version']}"
    if a == "conflict-modified":
        changed = ", ".join(plan.get("changed", [])[:5])
        return f"! modified {sid}: local changes in {changed} (needs --force; a backup is made first)"
    return f"! exists   {sid}: {plan['dest']} is not managed by BILLY (needs --force; a backup is made first)"


def backup(ctx: Context, dest: Path, sid: str) -> Path:
    bdir = ctx.target / REGISTRY_DIR / "backups"
    bdir.mkdir(parents=True, exist_ok=True)
    target = bdir / f"{sid}-{now_stamp()}"
    shutil.move(str(dest), str(target))
    return target


def apply_install(ctx: Context, plan: dict, registry: dict) -> str:
    sid, dest = plan["id"], plan["dest"]
    skill = ctx.skills[sid]
    ctx.target.mkdir(parents=True, exist_ok=True)
    staging_root = ctx.target / REGISTRY_DIR / "staging"
    staging_root.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=f"{sid}-", dir=staging_root))
    try:
        for rel, src in iter_skill_files(skill.path):
            out = staging / rel
            out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, out)  # content only: no permission bits, no execution
        copied = tree_hashes(staging)
        if copied != plan["source_files"]:
            raise BillyError(f"{sid}: copy verification failed")
        note = ""
        if dest.exists():
            if plan["action"].startswith("conflict"):
                note = f" (backup: {backup(ctx, dest, sid)})"
            else:
                shutil.rmtree(dest)
        os.replace(staging, dest)
    finally:
        if staging.exists():
            shutil.rmtree(staging, ignore_errors=True)
    registry["skills"][sid] = {
        "version": skill.version,
        "category": skill.category,
        "source": ctx.branding.get("repository"),
        "source_path": skill.path.relative_to(ctx.source).as_posix(),
        "source_commit": git_commit(ctx.source),
        "installed_at": now_stamp(),
        "files": plan["source_files"],
    }
    return note


# ---------------------------------------------------------------- commands

def target_dir(args, source: Path) -> tuple[Path, str]:
    if getattr(args, "target", None):
        return Path(args.target).expanduser().resolve(), "custom"
    if args.scope == "project":
        project = Path(args.project_dir or os.getcwd()).resolve()
        if project == source.resolve():
            raise BillyError("refusing to install into the BILLY repository itself; "
                             "that would expose the whole catalogue to every session opened here")
        return project / ".claude" / "skills", "project"
    return Path.home() / ".claude" / "skills", "user"


def cmd_install(ctx: Context, args) -> int:
    ids = ctx.resolve(args.skills, args.category, args.all)
    registry = ctx.load_registry()
    plans = [plan_install(ctx, sid, registry) for sid in ids]
    print(f"Target ({ctx.scope}): {ctx.target}")
    for p in plans:
        print("  " + describe(p))
    conflicts = [p for p in plans if p["action"].startswith("conflict")]
    work = [p for p in plans if p["action"] in ("install", "update")]
    if args.dry_run:
        print("Dry run: nothing changed.")
        return 0
    if conflicts:
        if not args.force:
            print(f"{len(conflicts)} skill(s) skipped because of local changes; re-run with --force to replace them.")
        elif confirm(f"Replace {len(conflicts)} locally modified/unmanaged skill(s)? Backups are kept.", args.yes):
            work += conflicts
        else:
            print("Not confirmed (use --yes in non-interactive shells). Conflicting skills skipped.")
    if len(work) > 1 and not confirm(f"Install/update {len(work)} skills?", args.yes or not sys.stdin.isatty()):
        print("Aborted.")
        return 1
    for p in work:
        note = apply_install(ctx, p, registry)
        ctx.save_registry(registry)
        print(f"  done: {p['id']}{note}")
    if work:
        print("Skills load on demand; start a new session or run /reload-skills if one is not listed.")
    return 1 if conflicts and not args.force else 0


def cmd_remove(ctx: Context, args) -> int:
    registry = ctx.load_registry()
    rc = 0
    for sid in args.skills:
        dest = safe_child(ctx.target, sid)
        entry = registry["skills"].get(sid)
        if entry is None:
            print(f"  skip {sid}: not installed by BILLY in {ctx.target} (nothing removed)")
            rc = 1
            continue
        if not dest.exists():
            print(f"  {sid}: directory already gone; dropping registry entry")
            if not args.dry_run:
                del registry["skills"][sid]
                ctx.save_registry(registry)
            continue
        current = tree_hashes(dest)
        managed = [r for r, h in entry["files"].items() if current.get(r) == h]
        modified = [r for r, h in entry["files"].items() if r in current and current[r] != h]
        extra = sorted(set(current) - set(entry["files"]))
        print(f"  remove {sid}: {len(managed)} managed file(s); "
              f"{len(modified)} modified, {len(extra)} untracked kept unless --force")
        if args.dry_run:
            continue
        if (modified or extra) and args.force:
            if not confirm(f"Delete {sid} including local changes? A backup is kept.", args.yes):
                print("  not confirmed; skipped")
                rc = 1
                continue
            print(f"  backup: {backup(ctx, dest, sid)}")
        else:
            for rel in managed:
                (dest / rel).unlink()
            for d in sorted((p for p in dest.rglob("*") if p.is_dir() and not p.is_symlink()),
                            key=lambda p: len(p.parts), reverse=True):
                if not any(d.iterdir()):
                    d.rmdir()
            if not any(dest.iterdir()):
                dest.rmdir()
            else:
                print(f"  kept local files in {dest}")
        del registry["skills"][sid]
        ctx.save_registry(registry)
    return rc


def cmd_update(ctx: Context, args) -> int:
    registry = ctx.load_registry()
    ids = args.skills or sorted(registry["skills"])
    if not ids:
        print(f"No BILLY skills installed in {ctx.target}")
        return 0
    missing = [s for s in ids if s not in registry["skills"]]
    if missing:
        raise BillyError(f"not installed by BILLY here: {', '.join(missing)}")
    args.skills, args.category, args.all = ids, None, False
    return cmd_install(ctx, args)


def matches(skill_like: dict, args) -> bool:
    if getattr(args, "category", None) and skill_like["category"] != args.category:
        return False
    if getattr(args, "tag", None) and args.tag.lower() not in skill_like["tags"]:
        return False
    if getattr(args, "status", None) and skill_like["status"] != args.status:
        return False
    return True


def rows(ctx: Context, include_planned: bool):
    out = [{"id": s.id, "category": s.category, "status": s.status, "version": s.version,
            "tags": s.tags, "title": s.title, "description": s.description} for s in ctx.skills.values()]
    if include_planned:
        out += [{"id": p["id"], "category": p["category"], "status": p["status"], "version": "-",
                 "tags": [], "title": p["id"], "description": ""} for p in ctx.planned.values()]
    return sorted(out, key=lambda r: (r["category"], r["id"]))


def print_rows(items, as_json: bool) -> None:
    if as_json:
        print(json.dumps(items, indent=2))
        return
    for r in items:
        print(f"{r['id']:<38} {r['status']:<13} {r['version']:<7} {r['category']}")
    print(f"{len(items)} skill(s)")


def cmd_list(ctx: Context, args) -> int:
    include_planned = args.planned or args.status in ("planned", "in-progress")
    print_rows([r for r in rows(ctx, include_planned) if matches(r, args)], args.json)
    return 0


def cmd_search(ctx: Context, args) -> int:
    q = args.query.lower()
    hits = [r for r in rows(ctx, True)
            if q in " ".join([r["id"], r["title"], r["description"], " ".join(r["tags"])]).lower()
            and matches(r, args)]
    print_rows(hits, args.json)
    return 0 if hits else 1


def cmd_info(ctx: Context, args) -> int:
    sid = args.skill
    repo = ctx.branding.get("repository", "OWNER/REPO")
    if sid in ctx.planned:
        p = ctx.planned[sid]
        print(f"{sid}\n  status: {p['status']} (not installable yet)\n  category: {p['category']}")
        return 0
    if sid not in ctx.skills:
        raise BillyError(f"unknown skill {sid!r}")
    s = ctx.skills[sid]
    files = [rel for rel, _ in iter_skill_files(s.path)]
    print(f"{s.title} ({s.id})\n  {s.description}")
    print(f"  category: {s.category}\n  version: {s.version}\n  status: {s.status}")
    print(f"  tags: {', '.join(s.tags)}\n  tested with: {', '.join(s.compatibility) or 'none'}")
    print(f"  path: {s.path.relative_to(ctx.source).as_posix()}\n  files ({len(files)}): {', '.join(files)}")
    print("Install:")
    print(f"  python3 billy install {sid} --scope user")
    print(f"  npx skills add {repo} --skill {sid} -a claude-code -g")
    print(f"  cp -R {s.path.relative_to(ctx.source).as_posix()} ~/.claude/skills/")
    return 0


def cmd_validate(ctx: Context, args) -> int:
    scripts = ctx.source / "scripts"
    sys.path.insert(0, str(scripts))
    try:
        import validate_skills  # noqa: E402
    except ImportError as exc:
        raise BillyError(f"validator not found in {scripts}: {exc}") from exc
    return validate_skills.main([])


def cmd_doctor(ctx: Context, args) -> int:
    problems = 0
    print(f"python: {sys.version.split()[0]}" + ("" if sys.version_info >= (3, 9) else "  (!) 3.9+ required"))
    print(f"source: {ctx.source} ({len(ctx.skills)} installable, {len(ctx.planned)} planned)")
    bad = [s.id for s in ctx.skills.values() if s.errors]
    if bad:
        problems += 1
        print(f"  (!) skills with metadata errors: {', '.join(bad)}")
    scopes = {"user": Path.home() / ".claude" / "skills"}
    if ctx.scope in ("project", "custom"):
        scopes[ctx.scope] = ctx.target
    seen: dict = {}
    for name, tdir in scopes.items():
        print(f"{name}: {tdir}" + ("" if tdir.exists() else " (does not exist yet)"))
        if not tdir.exists():
            continue
        if not os.access(tdir, os.W_OK):
            problems += 1
            print("  (!) not writable")
        try:
            reg = read_registry(tdir)
        except BillyError as exc:
            problems += 1
            print(f"  (!) {exc}")
            continue
        for sid, entry in sorted(reg["skills"].items()):
            d = tdir / sid
            state = "ok"
            if not d.exists():
                state, problems = "missing on disk", problems + 1
            elif tree_hashes(d) != entry["files"]:
                state = "locally modified"
            src = ctx.skills.get(sid)
            if src and src.version != entry["version"]:
                state += f"; update available {entry['version']} -> {src.version}"
            print(f"  {sid} {entry['version']}: {state}")
            seen.setdefault(sid, []).append(name)
        unmanaged = sorted(p.name for p in tdir.iterdir()
                           if p.is_dir() and not p.name.startswith(".") and p.name not in reg["skills"])
        if unmanaged:
            print(f"  other skills (not managed by BILLY, untouched): {', '.join(unmanaged)}")
    for sid, where in seen.items():
        if len(where) > 1:
            print(f"  note: {sid} installed in {', '.join(where)}; Claude Code prefers the personal (user) copy")
    print("no problems found" if not problems else f"{problems} problem(s) found")
    return 1 if problems else 0


# ---------------------------------------------------------------- CLI

def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="billy", description=__doc__.splitlines()[0])
    ap.add_argument("--source", help="repository root containing skills/ (default: this clone)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def scoped(p):
        p.add_argument("--scope", choices=["user", "project"], default="user",
                       help="user: ~/.claude/skills (default); project: <project>/.claude/skills")
        p.add_argument("--project-dir", help="project root for --scope project (default: cwd)")
        p.add_argument("--target", help="explicit skills directory (other agents, testing)")
        p.add_argument("--dry-run", action="store_true", help="show the plan, change nothing")
        p.add_argument("-y", "--yes", action="store_true", help="answer yes to confirmations")
        p.add_argument("--force", action="store_true", help="replace locally modified/unmanaged copies (backup first)")

    def filters(p):
        p.add_argument("--category")
        p.add_argument("--tag", help="filter by tag / technology, e.g. postgresql")
        p.add_argument("--status")
        p.add_argument("--json", action="store_true")

    p = sub.add_parser("list", help="list skills")
    filters(p)
    p.add_argument("--planned", action="store_true", help="include planned skills")
    p = sub.add_parser("search", help="search id, title, description and tags")
    p.add_argument("query")
    filters(p)
    p = sub.add_parser("info", help="show details and install commands")
    p.add_argument("skill")
    p = sub.add_parser("install", help="install one or more skills")
    p.add_argument("skills", nargs="*")
    p.add_argument("--category", help="install every installable skill in a category")
    p.add_argument("--all", action="store_true", help="install the whole collection (explicit opt-in)")
    scoped(p)
    p = sub.add_parser("remove", help="remove skills installed by BILLY (only files it manages)")
    p.add_argument("skills", nargs="+")
    scoped(p)
    p = sub.add_parser("update", help="update installed skills (all BILLY-managed if none named)")
    p.add_argument("skills", nargs="*")
    scoped(p)
    sub.add_parser("validate", help="run repository validation")
    p = sub.add_parser("doctor", help="check environment and installed skills")
    p.add_argument("--scope", choices=["user", "project"], default="user")
    p.add_argument("--project-dir")
    p.add_argument("--target")
    return ap


COMMANDS = {"list": cmd_list, "search": cmd_search, "info": cmd_info, "install": cmd_install,
            "remove": cmd_remove, "update": cmd_update, "validate": cmd_validate, "doctor": cmd_doctor}


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        source = Path(args.source).resolve() if args.source else find_repo_root()
        if not hasattr(args, "scope"):
            args.scope, args.target, args.project_dir = "user", None, None
        target, scope = target_dir(args, source)
        ctx = Context(source, target, scope)
        return COMMANDS[args.cmd](ctx, args)
    except (BillyError, FileNotFoundError, ValueError) as exc:
        print(f"billy: error: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("interrupted", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
