#!/usr/bin/env python3
"""Audit GitHub Actions workflow files for security and hygiene issues that
are often traded away when optimising pipelines for speed.

Checks:
  unpinned-action       `uses:` not pinned to a full 40-char commit SHA
                        (local `./` actions are skipped; docker:// needs @sha256)
  missing-permissions   no top-level `permissions:` key
  pull-request-target   workflow triggered by `pull_request_target`
  missing-timeout       job without job-level `timeout-minutes`
                        (reusable-workflow call jobs are skipped)
  event-in-run          `${{ github.event.* }}` interpolated inside a `run:` script

Heuristic: line-based parsing of block-style YAML (no PyYAML). Flow-style
mappings, anchors/aliases and unusual indentation can cause misses or false
positives. Read-only; prints findings, never modifies files.

Usage: python3 gha_audit.py [PATH ...]
  PATH is a workflow file or a directory (a repo root containing
  .github/workflows, or a workflows directory). Default: current directory.
  Exit 0 if clean, 1 if findings, 2 on usage error.
"""
import re
import sys
from pathlib import Path

USES = re.compile(r"^\s*(?:-\s+)?uses:\s*['\"]?([^'\"\s#]+)")
SHA = re.compile(r"^[0-9a-f]{40}$")
RUN = re.compile(r"^(\s*(?:-\s+)?)run:\s*(.*)$")
BLOCK = re.compile(r"^[|>][+-]?\d*\s*(#.*)?$")
EVENT_EXPR = re.compile(r"\$\{\{\s*github\.event\.")
KEY = re.compile(r"^\s*(?:-\s+)?['\"]?([A-Za-z0-9_.-]+)['\"]?\s*:(?:\s|$)")

MESSAGES = {
    "unpinned-action": "Action '{}' is not pinned to a full commit SHA; tags and branches are mutable.",
    "missing-permissions": "No top-level 'permissions:'; GITHUB_TOKEN gets the repository/org default scope.",
    "pull-request-target": "'pull_request_target' runs with secrets and a write token in the base repo context; never check out or run PR code in it.",
    "missing-timeout": "Job '{}' has no 'timeout-minutes'; a hung job runs until the platform default limit.",
    "event-in-run": "'${{ github.event.* }}' interpolated in a run script allows script injection; pass it via env: and quote \"$VAR\".",
}


def _indent(line):
    return len(line) - len(line.lstrip(" "))


def _skip(line):
    s = line.strip()
    return not s or s.startswith("#")


def check_uses(ref):
    """Return True if a `uses:` reference is acceptably pinned."""
    if ref.startswith("./"):
        return True
    if ref.startswith("docker://"):
        return "@sha256:" in ref
    if "@" not in ref:
        return False
    return bool(SHA.match(ref.rsplit("@", 1)[1]))


def _jobs(lines):
    """Yield (name, line_index, [child lines]) for each job under top-level `jobs:`."""
    in_jobs, job_indent, current = False, None, None
    for i, line in enumerate(lines):
        if _skip(line):
            continue
        ind = _indent(line)
        if ind == 0:
            if current:
                yield current
                current = None
            in_jobs = line.rstrip() == "jobs:" or line.startswith("jobs:")
            continue
        if not in_jobs:
            continue
        if job_indent is None:
            job_indent = ind
        m = KEY.match(line)
        if ind == job_indent and m:
            if current:
                yield current
            current = (m.group(1), i, [])
        elif current and ind > job_indent:
            current[2].append(line)
    if current:
        yield current


def audit(text):
    """Return a sorted list of (rule_id, line_no, message) for one workflow text."""
    lines = text.splitlines()
    findings = []
    if not any(re.match(r"^['\"]?permissions['\"]?\s*:", l) for l in lines):
        findings.append(("missing-permissions", 1, MESSAGES["missing-permissions"]))

    run_indent = None  # key column of the open block-scalar run:, if any
    for n, line in enumerate(lines, 1):
        if run_indent is not None:
            if not line.strip() or _indent(line) > run_indent:
                if EVENT_EXPR.search(line):
                    findings.append(("event-in-run", n, MESSAGES["event-in-run"]))
                continue
            run_indent = None
        if _skip(line):
            continue
        if re.search(r"\bpull_request_target\b", line.split("#", 1)[0]):
            findings.append(("pull-request-target", n, MESSAGES["pull-request-target"]))
        m = USES.match(line)
        if m and not check_uses(m.group(1)):
            findings.append(("unpinned-action", n, MESSAGES["unpinned-action"].format(m.group(1))))
        m = RUN.match(line)
        if m:
            value = m.group(2)
            if BLOCK.match(value):
                run_indent = len(m.group(1))
            elif EVENT_EXPR.search(value):
                findings.append(("event-in-run", n, MESSAGES["event-in-run"]))

    for name, idx, body in _jobs(lines):
        child = min((_indent(l) for l in body if not _skip(l)), default=None)
        keys = {KEY.match(l).group(1) for l in body
                if not _skip(l) and _indent(l) == child and KEY.match(l)}
        if "uses" in keys or "timeout-minutes" in keys:
            continue
        findings.append(("missing-timeout", idx + 1, MESSAGES["missing-timeout"].format(name)))
    return sorted(findings, key=lambda f: (f[1], f[0]))


def workflow_files(path):
    """Expand a CLI path into workflow files."""
    p = Path(path)
    if p.is_file():
        return [p]
    if (p / ".github" / "workflows").is_dir():
        p = p / ".github" / "workflows"
    return sorted(list(p.glob("*.yml")) + list(p.glob("*.yaml")))


def main(argv):
    if argv and argv[0] in ("-h", "--help"):
        print(__doc__.strip())
        return 2
    files = [f for a in (argv or ["."]) for f in workflow_files(a)]
    if not files:
        print("No workflow files found.")
        return 2
    total = 0
    for f in files:
        for rule_id, line, message in audit(f.read_text(encoding="utf-8")):
            total += 1
            print(f"{f}:{line}: [{rule_id}] {message}")
    print(f"{total} finding(s) in {len(files)} file(s). Heuristic only: confirm each finding in context.")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
