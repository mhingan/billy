#!/usr/bin/env python3
"""Static and quality validation for every Skill and the catalogue sources.

Usage:
  python3 scripts/validate_skills.py              # validate, exit 1 on errors
  python3 scripts/validate_skills.py --report     # also write catalog/quality-report.json
  python3 scripts/validate_skills.py --skill ID   # limit to some skills (repeatable)

Never executes Skill scripts: Python files are parsed with `ast` only.
The quality rubric is evidence-based heuristics; technical correctness still needs human review.
"""
from __future__ import annotations

import argparse
import ast
import json
import pkgutil
import re
import sys
import sysconfig
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "installer"))
from skillmeta import NAME_RE, discover_skills, iter_skill_files, load_json  # noqa: E402

SPEC_KEYS = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
CLAUDE_CODE_KEYS = {"disable-model-invocation", "user-invocable", "argument-hint", "context", "agent"}
REQUIRED_META = ("title", "version", "status", "tags", "tested-with")
SECTIONS = ["Purpose", "When to use", "Scope and boundaries", "Preconditions", "Workflow",
            "Decision criteria", "Safety requirements", "Verification", "Expected output",
            "Failure conditions"]
SEMVER = re.compile(r"^\d+\.\d+\.\d+(-[0-9A-Za-z.-]+)?$")
PLACEHOLDER = re.compile(r"\b(TODO|TBD|FIXME|XXX|lorem ipsum)\b|\bplaceholder\b(?! text)", re.I)
LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
DESC_MIN, DESC_WARN, DESC_MAX = 80, 300, 400
BODY_WARN_LINES, BODY_MAX_LINES = 300, 500
CHARS_PER_TOKEN = 4  # see docs/token-efficiency.md


def sections(body: str) -> dict:
    """Map '## Title' -> section text."""
    out, current = {}, None
    for line in body.splitlines():
        m = re.match(r"^## (.+?)\s*$", line)
        if m:
            current = m.group(1)
            out[current] = []
        elif current:
            out[current].append(line)
    return {k: "\n".join(v).strip() for k, v in out.items()}


def words(text: str) -> set:
    return set(re.findall(r"[a-z]{4,}", text.lower()))


def check_links(skill_dir: Path, md_file: Path, text: str, errors: list) -> None:
    for target in LINK.findall(text):
        if re.match(r"^[a-z]+:", target) or target.startswith("#"):
            continue
        path = target.split("#", 1)[0]
        resolved = (md_file.parent / path).resolve()
        rel = md_file.relative_to(skill_dir).as_posix()
        if skill_dir.resolve() not in resolved.parents and resolved != skill_dir.resolve():
            errors.append(f"{rel}: link escapes skill directory: {target}")
        elif not resolved.exists():
            errors.append(f"{rel}: broken link: {target}")


def stdlib_names() -> set:
    names = set(getattr(sys, "stdlib_module_names", ()))
    if names:
        return names
    stdlib = Path(sysconfig.get_path("stdlib"))
    names.update(sys.builtin_module_names)
    for path in (stdlib, stdlib / "lib-dynload"):
        if path.is_dir():
            names.update(module.name for module in pkgutil.iter_modules([str(path)]))
    return names


def check_script(path: Path, errors: list, rel: str) -> None:
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except SyntaxError as exc:
        errors.append(f"{rel}: syntax error: {exc}")
        return
    allowed = stdlib_names() | {"__future__"}
    for node in ast.walk(tree):
        mods = []
        if isinstance(node, ast.Import):
            mods = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            mods = [node.module]
        for m in mods:
            if m.split(".")[0] not in allowed:
                errors.append(f"{rel}: non-stdlib import {m!r} (declare and document it or remove it)")
    if not ast.get_docstring(tree):
        errors.append(f"{rel}: missing module docstring with usage")


def validate_skill(skill, ctx: dict) -> dict:
    errors, warnings = list(skill.errors), []
    fm, sdir = skill.frontmatter, skill.path
    rel_dir = sdir.relative_to(ROOT).as_posix()
    if fm:
        unknown = set(fm) - SPEC_KEYS - CLAUDE_CODE_KEYS
        if unknown:
            errors.append(f"unsupported frontmatter keys: {sorted(unknown)}")
        cc = set(fm) & CLAUDE_CODE_KEYS
        if cc:
            warnings.append(f"Claude Code-only keys {sorted(cc)} reduce portability to other Agent Skills tools")
        name = fm.get("name")
        if name != sdir.name:
            errors.append(f"name {name!r} does not match directory {sdir.name!r}")
        if not isinstance(name, str) or not NAME_RE.match(name or "") or len(name) > 64:
            errors.append("name must be 1-64 chars of lowercase letters, digits and single hyphens")
        desc = fm.get("description")
        if not isinstance(desc, str) or not desc.strip():
            errors.append("description is required")
            desc = ""
        elif len(desc) > DESC_MAX:
            errors.append(f"description is {len(desc)} chars; BILLY limit is {DESC_MAX} (spec max 1024)")
        elif len(desc) < DESC_MIN:
            errors.append(f"description is {len(desc)} chars; too vague below {DESC_MIN}")
        elif len(desc) > DESC_WARN:
            warnings.append(f"description is {len(desc)} chars; aim for <= {DESC_WARN}")
        if desc and "use when" not in desc.lower():
            warnings.append("description should state when to use the skill ('Use when ...')")
        meta = fm.get("metadata")
        if not isinstance(meta, dict):
            errors.append("metadata map is required")
            meta = {}
        for k, v in meta.items():
            if not isinstance(v, str):
                errors.append(f"metadata.{k} must be a string (quote it)")
        for k in REQUIRED_META:
            if k not in meta:
                errors.append(f"metadata.{k} is required")
        if "version" in meta and not SEMVER.match(str(meta["version"])):
            errors.append(f"metadata.version {meta['version']!r} is not semver")
        if meta.get("status") and meta["status"] not in ctx["statuses"]:
            errors.append(f"metadata.status {meta['status']!r} not in {ctx['statuses']}")
        if meta.get("status") == "planned":
            errors.append("planned skills belong in catalog/planned.json, not as SKILL.md")
    if skill.category not in ctx["categories"]:
        errors.append(f"category directory {skill.category!r} is not in catalog/taxonomy.json")

    body = skill.body
    secs = sections(body)
    present = [s for s in SECTIONS if s in secs]
    missing = [s for s in SECTIONS if s not in secs]
    if missing:
        errors.append(f"missing sections: {missing}")
    order = [s for s in secs if s in SECTIONS]
    if not missing and order != SECTIONS:
        warnings.append("sections are not in the standard order")
    for s in present:
        if len(secs[s]) < 40:
            errors.append(f"section '{s}' is empty or trivially short")
    lines = body.count("\n") + 1
    if lines > BODY_MAX_LINES:
        errors.append(f"SKILL.md body has {lines} lines (spec guidance < {BODY_MAX_LINES})")
    elif lines > BODY_WARN_LINES:
        warnings.append(f"SKILL.md body has {lines} lines; consider moving detail to references/")

    try:
        files = dict(iter_skill_files(sdir))
    except ValueError as exc:
        errors.append(str(exc))
        files = {}
    for rel, p in files.items():
        if p.suffix == ".md":
            text = p.read_text(encoding="utf-8")
            check_links(sdir, p, text, errors)
            if PLACEHOLDER.search(text) and skill.status in ("stable", "experimental"):
                errors.append(f"{rel}: placeholder text ({PLACEHOLDER.search(text).group(0)!r})")
        if rel.startswith("scripts/") and p.suffix == ".py":
            check_script(p, errors, rel)
    if "README.md" not in files:
        errors.append("README.md is required")

    scripts = [r for r in files if r.startswith("scripts/") and r.endswith(".py")]
    if scripts:
        test = ROOT / "tests" / "unit" / f"test_skill_{skill.id.replace('-', '_')}.py"
        if not test.is_file():
            errors.append(f"scripts present but no tests at {test.relative_to(ROOT).as_posix()}")

    scenarios = []
    evals = sdir / "evals" / "evals.json"
    if not evals.is_file():
        errors.append("evals/evals.json is required")
    else:
        try:
            data = json.loads(evals.read_text(encoding="utf-8"))
            if data.get("skill") != skill.id:
                errors.append("evals.json 'skill' does not match skill id")
            scenarios = data.get("scenarios", [])
            if len(scenarios) < 3:
                errors.append(f"evals.json needs >= 3 scenarios (has {len(scenarios)})")
            ids = set()
            for sc in scenarios:
                if not sc.get("id") or not sc.get("prompt") or not sc.get("expected"):
                    errors.append(f"eval scenario missing id/prompt/expected: {sc.get('id')}")
                if sc.get("id") in ids:
                    errors.append(f"duplicate eval id {sc.get('id')}")
                ids.add(sc.get("id"))
                for chk in sc.get("expected", []) + sc.get("forbidden", []):
                    try:
                        re.compile(chk["pattern"])
                    except (re.error, KeyError, TypeError) as exc:
                        errors.append(f"eval {sc.get('id')}: bad pattern: {exc}")
        except json.JSONDecodeError as exc:
            errors.append(f"evals.json invalid JSON: {exc}")

    rubric = score(skill, secs, files, scenarios, ctx)
    return {"id": skill.id, "category": skill.category, "path": rel_dir, "status": skill.status,
            "errors": errors, "warnings": warnings, "rubric": rubric,
            "rubric_total": sum(v["score"] for v in rubric.values()),
            "rubric_max": 2 * len(rubric)}


def score(skill, secs: dict, files: dict, scenarios: list, ctx: dict) -> dict:
    """0-2 per criterion with the evidence used. Heuristic, deterministic."""
    def crit(points, evidence):
        return {"score": max(0, min(2, points)), "evidence": evidence}

    desc = skill.description
    sim = max((len(words(desc) & w) / max(1, len(words(desc) | w))
               for sid, w in ctx["desc_words"].items() if sid != skill.id), default=0.0)
    wf = secs.get("Workflow", "")
    steps = len(re.findall(r"^\s*\d+\.\s", wf, re.M))
    when = secs.get("When to use", "")
    ver = secs.get("Verification", "")
    ver_items = len(re.findall(r"^\s*(\d+\.|-)\s", ver, re.M))
    safety = secs.get("Safety requirements", "")
    decision = secs.get("Decision criteria", "")
    refs = [r for r in files if r.startswith("references/")]
    linked = [r for r in refs if r in skill.body]
    ref_sources = sum(1 for r in refs if "http" in files[r].read_text(encoding="utf-8"))
    tokens = len(skill.body) // CHARS_PER_TOKEN
    fail = secs.get("Failure conditions", "")
    return {
        "specificity": crit((DESC_MIN <= len(desc) <= DESC_WARN) + (sim < 0.35),
                            f"description {len(desc)} chars; max word overlap with another skill {sim:.2f}"),
        "actionability": crit((steps >= 5) + (steps >= 7 or "`" in wf), f"{steps} numbered workflow steps"),
        "scope_clarity": crit(("do not use" in when.lower()) + bool(re.search(r"`[a-z0-9-]+`", when)),
                              "explicit exclusions and named neighbouring skills"),
        "workflow_completeness": crit(2 * all(s in secs for s in SECTIONS) - (len(fail) < 80),
                                      f"{sum(s in secs for s in SECTIONS)}/{len(SECTIONS)} sections"),
        "verification_quality": crit((ver_items >= 3) + ("`" in ver), f"{ver_items} verification items"),
        "safety": crit(bool(re.search(r"approv|confirm|sign-?off", safety, re.I)) + (len(safety) > 200),
                       "requires human approval for risky actions"),
        "decision_support": crit(("|" in decision) + (len(decision) > 300), "decision table / trade-offs"),
        "context_efficiency": crit((tokens <= 5000) + (len(desc) <= DESC_WARN and tokens <= 3500),
                                   f"~{tokens} body tokens (estimate)"),
        "reference_quality": crit((not refs or len(linked) == len(refs)) + (not refs or ref_sources > 0),
                                  f"{len(refs)} references, {len(linked)} linked, {ref_sources} cite sources"),
        "evaluability": crit((len(scenarios) >= 3) + any(s.get("forbidden") for s in scenarios),
                             f"{len(scenarios)} eval scenarios"),
        "technical_correctness": {"score": 0, "evidence": "not machine-verifiable; requires maintainer review"},
    }


def validate_catalog(skills, ctx: dict) -> list:
    errors = []
    seen = {}
    for s in skills:
        if s.id in seen:
            errors.append(f"duplicate skill id {s.id} in {seen[s.id]} and {s.category}")
        seen[s.id] = s.category
    for p in ctx["planned"]:
        if p["id"] in seen:
            errors.append(f"{p['id']} is implemented but still listed in catalog/planned.json")
        if p["category"] not in ctx["categories"]:
            errors.append(f"planned {p['id']}: unknown category {p['category']}")
        if p["status"] not in ("planned", "in-progress"):
            errors.append(f"planned {p['id']}: status must be planned or in-progress")
        if not NAME_RE.match(p["id"]):
            errors.append(f"planned {p['id']}: invalid id")
    ids = [p["id"] for p in ctx["planned"]]
    if len(ids) != len(set(ids)):
        errors.append("duplicate ids in catalog/planned.json")
    active = ROOT / ".claude" / "skills"
    if active.is_dir() and any(active.glob("*/SKILL.md")):
        errors.append(".claude/skills in the repository must not contain catalogue skills")
    return errors


def build_context(skills) -> dict:
    tax = load_json(ROOT / "catalog" / "taxonomy.json")
    return {"categories": {c["id"] for c in tax["categories"]}, "statuses": tax["statuses"],
            "planned": load_json(ROOT / "catalog" / "planned.json")["skills"],
            "desc_words": {s.id: words(s.description) for s in skills}}


def run(only=None) -> tuple[list, list]:
    skills = discover_skills(ROOT)
    ctx = build_context(skills)
    results = [validate_skill(s, ctx) for s in skills if not only or s.id in only]
    return results, validate_catalog(skills, ctx)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Validate BILLY skills")
    ap.add_argument("--report", action="store_true", help="write catalog/quality-report.json")
    ap.add_argument("--skill", action="append", help="validate only this skill id")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    results, cat_errors = run(args.skill)
    n_err = sum(len(r["errors"]) for r in results) + len(cat_errors)
    for e in cat_errors:
        print(f"catalog: error: {e}")
    for r in results:
        for e in r["errors"]:
            print(f"{r['path']}: error: {e}")
        if not args.quiet:
            for w in r["warnings"]:
                print(f"{r['path']}: warning: {w}")
    if args.report:
        report = {
            "_comment": "Generated by scripts/validate_skills.py --report. Heuristic rubric (0-2 per "
                        "criterion); technical_correctness is always 0 here because it needs human review.",
            "skills": [{k: r[k] for k in ("id", "status", "rubric_total", "rubric_max", "rubric")}
                       | {"errors": len(r["errors"]), "warnings": len(r["warnings"])} for r in results],
        }
        (ROOT / "catalog" / "quality-report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"{len(results)} skill(s) checked, {n_err} error(s), "
          f"{sum(len(r['warnings']) for r in results)} warning(s)")
    return 1 if n_err else 0


if __name__ == "__main__":
    sys.exit(main())
