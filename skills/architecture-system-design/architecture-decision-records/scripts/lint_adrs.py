#!/usr/bin/env python3
"""Lint a directory of Architecture Decision Records (ADRs).

Checks numbered files named NNNN-title.md for: duplicate numbers, numbering
gaps, missing or unknown status, superseded ADRs without a successor,
supersession links to missing ADRs, one-sided supersession, and relative
Markdown links to .md files that do not exist in the directory.

Read-only: reads files in the given directory, writes only to stdout.
Usage: python3 lint_adrs.py ADR_DIR   (exit 1 if findings, 2 on usage error)
"""
import os
import re
import sys

FILENAME = re.compile(r"^(\d{3,5})-[^/\\]+\.md$")
STATUSES = ("proposed", "accepted", "rejected", "deprecated", "superseded")
STATUS_LINE = re.compile(r"^\s*[*-]?\s*\**status\**\s*:\s*(.+?)\s*$", re.I | re.M)
STATUS_HEADING = re.compile(r"^#{1,6}\s*status\s*$", re.I)
LINK_TARGET = re.compile(r"\]\((?:\./)?([^)\s/#]+\.md)(?:#[^)]*)?\)")
REF_FILE = re.compile(r"\b(\d{3,5})-[\w.-]*\.md\b")
REF_ID = re.compile(r"\badr[-_ #]?0*(\d+)\b", re.I)


def adr_number(filename):
    """Return the ADR number for a conforming filename, else None."""
    m = FILENAME.match(filename)
    return int(m.group(1)) if m else None


def parse_status(text):
    """Return the normalised status word, or None if no status is declared."""
    m = STATUS_LINE.search(text)
    raw = m.group(1) if m else None
    if raw is None:
        lines = text.splitlines()
        for i, line in enumerate(lines):
            if STATUS_HEADING.match(line.strip()):
                for nxt in lines[i + 1:]:
                    if nxt.strip().startswith("#"):
                        break
                    if nxt.strip():
                        raw = nxt
                        break
                break
    if raw is None:
        return None
    word = re.sub(r"[*_`\[\]>-]", " ", raw).strip().lower()
    return word.split()[0] if word else None


def _numbers(line):
    found = {int(n) for n in REF_FILE.findall(line)}
    found |= {int(n) for n in REF_ID.findall(line)}
    return found


def parse_supersession(text):
    """Return (superseded_by, supersedes) as sets of ADR numbers."""
    by, sup = set(), set()
    for line in text.splitlines():
        low = line.lower()
        if "superseded by" in low:
            by |= _numbers(line)
        elif "supersedes" in low:
            sup |= _numbers(line)
    return by, sup


def lint(files):
    """Lint ADRs. `files` maps filename -> text. Return sorted (file, rule, message)."""
    findings = []
    adrs = {}
    by_number = {}
    for name in sorted(files):
        if "template" in name.lower():
            continue
        num = adr_number(name)
        if num is None:
            continue
        by_number.setdefault(num, []).append(name)
        by, sup = parse_supersession(files[name])
        adrs[name] = {"num": num, "status": parse_status(files[name]), "by": by, "sup": sup}

    for num, names in sorted(by_number.items()):
        if len(names) > 1:
            for name in names:
                findings.append((name, "duplicate-number", f"ADR number {num:04d} is used by {len(names)} files."))
    if by_number:
        for missing in sorted(set(range(min(by_number), max(by_number) + 1)) - set(by_number)):
            findings.append(("-", "numbering-gap", f"No ADR numbered {missing:04d}; keep rejected ADRs instead of deleting."))

    for name, adr in sorted(adrs.items()):
        status = adr["status"]
        if status is None:
            findings.append((name, "missing-status", "No status declared (expected Status line or Status section)."))
        elif status not in STATUSES:
            findings.append((name, "unknown-status", f"Status '{status}' is not one of {', '.join(STATUSES)}."))
        if status == "superseded" and not adr["by"]:
            findings.append((name, "superseded-without-successor", "Status is superseded but no 'Superseded by' ADR is referenced."))
        for ref in sorted(adr["by"] | adr["sup"]):
            if ref not in by_number:
                findings.append((name, "dangling-supersession", f"References ADR {ref:04d}, which does not exist."))
        for ref in sorted(adr["sup"]):
            for target in by_number.get(ref, []):
                t = adrs[target]
                if t["status"] != "superseded" or adr["num"] not in t["by"]:
                    findings.append((target, "one-sided-supersession",
                                     f"{name} supersedes it, but it is not marked 'Superseded by' ADR {adr['num']:04d}."))

    for name in sorted(files):
        if "template" in name.lower():
            continue
        for target in LINK_TARGET.findall(files[name]):
            if target not in files:
                findings.append((name, "broken-link", f"Link to {target} does not resolve in this directory."))
    return sorted(set(findings))


def main(argv):
    if len(argv) != 1 or not os.path.isdir(argv[0]):
        print(__doc__.strip())
        return 2
    root = argv[0]
    files = {}
    for name in sorted(os.listdir(root)):
        path = os.path.join(root, name)
        if name.endswith(".md") and os.path.isfile(path):
            with open(path, encoding="utf-8") as fh:
                files[name] = fh.read()
    findings = lint(files)
    for name, rule, message in findings:
        print(f"{name}: [{rule}] {message}")
    print(f"{len(findings)} finding(s) in {len(files)} Markdown file(s).")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
