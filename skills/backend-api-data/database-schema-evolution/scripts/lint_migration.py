#!/usr/bin/env python3
"""Flag common zero-downtime hazards in raw SQL migration files.

Read-only heuristic: parses text, never connects to a database.
Usage: python3 lint_migration.py FILE [FILE ...]   (exit 1 if findings)
"""
import re
import sys

RULES = [
    ("index-not-concurrent", r"\bcreate\s+(unique\s+)?index\s+(?!concurrently)",
     "CREATE INDEX without CONCURRENTLY blocks writes for the whole build (PostgreSQL)."),
    ("set-not-null", r"\balter\s+column\s+\w+\s+set\s+not\s+null",
     "SET NOT NULL scans the table under ACCESS EXCLUSIVE unless a validated CHECK exists."),
    ("fk-validated-inline", r"\bforeign\s+key\b(?![^;]*\bnot\s+valid\b)",
     "Foreign key added without NOT VALID validates under lock; validate separately."),
    ("check-validated-inline", r"\badd\s+constraint\s+\w+\s+check\b(?![^;]*\bnot\s+valid\b)",
     "CHECK constraint added without NOT VALID scans the table under lock."),
    ("type-change", r"\balter\s+column\s+\w+\s+(set\s+data\s+)?type\b",
     "Column type change may rewrite the table; confirm it is binary-coercible."),
    ("rename", r"\brename\s+(column\s+)?\w+\s+to\b",
     "RENAME breaks running code that uses the old name; use expand/contract."),
    ("drop", r"\bdrop\s+(table|column)\b",
     "DROP is irreversible; require backup reference and confirm no deployed reader."),
    ("unbounded-update", r"(?<!on\s)\b(update\s+\w+|delete\s+from\s+\w+)(?![^;]*\bwhere\b)[^;]*;",
     "UPDATE/DELETE without WHERE touches the whole table in one transaction."),
    ("volatile-default", r"\badd\s+column\b[^;]*\bdefault\s+(random\(|clock_timestamp\(|gen_random_uuid\(|uuid_generate)",
     "Volatile default forces a table rewrite."),
]
LOCK_TIMEOUT = re.compile(r"\bset\s+(local\s+)?lock_timeout\b", re.I)
DDL = re.compile(r"\balter\s+table\b", re.I)


def strip_comments(sql):
    sql = re.sub(r"/\*.*?\*/", " ", sql, flags=re.S)
    return re.sub(r"--[^\n]*", " ", sql)


def lint(sql):
    """Return list of (rule_id, line_no, message)."""
    clean = strip_comments(sql)
    findings = []
    for rule_id, pattern, message in RULES:
        for m in re.finditer(pattern, clean, re.I):
            findings.append((rule_id, clean.count("\n", 0, m.start()) + 1, message))
    if DDL.search(clean) and not LOCK_TIMEOUT.search(clean):
        findings.append(("no-lock-timeout", 1, "ALTER TABLE without SET lock_timeout can queue behind long transactions."))
    return sorted(findings, key=lambda f: (f[1], f[0]))


def main(argv):
    if not argv:
        print(__doc__.strip())
        return 2
    total = 0
    for path in argv:
        with open(path, encoding="utf-8") as fh:
            for rule_id, line, message in lint(fh.read()):
                total += 1
                print(f"{path}:{line}: [{rule_id}] {message}")
    print(f"{total} finding(s). Heuristic only: review each against the engine version in use.")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
