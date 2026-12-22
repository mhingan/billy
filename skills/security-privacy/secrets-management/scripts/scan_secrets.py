#!/usr/bin/env python3
"""Find likely hard-coded secrets in files and directories without revealing them.

Regex rules for well-known credential formats plus an entropy check for values
assigned to secret-looking names. Output never contains a secret value: each
finding prints file:line, the rule id and a redacted fingerprint (a short
prefix and the length). Read-only; skips binary files, VCS metadata and
vendored dependency directories. A line containing "scan-secrets: allow" is
ignored (use for documented, non-secret examples).

Usage: python3 scan_secrets.py PATH [PATH ...]   (exit 1 if findings, 2 on usage error)
"""
import math
import os
import re
import sys

SKIP_DIRS = {".git", ".hg", ".svn", "node_modules", "__pycache__", ".venv", "venv", ".tox"}
MAX_BYTES = 5 * 1024 * 1024
ALLOW_PRAGMA = "scan-secrets: allow"

# (rule_id, compiled regex, index of the group holding the secret value)
RULES = [
    ("aws-access-key-id", re.compile(r"\b((?:AKIA|ASIA)[0-9A-Z]{16})\b"), 1),
    ("github-token", re.compile(r"\b(gh[pousr]_[A-Za-z0-9]{36,255})\b"), 1),
    ("github-fine-grained-pat", re.compile(r"\b(github_pat_[A-Za-z0-9_]{60,255})\b"), 1),
    ("gitlab-pat", re.compile(r"\b(glpat-[A-Za-z0-9_\-]{20,})"), 1),
    ("slack-token", re.compile(r"\b(xox[abprs]-[A-Za-z0-9\-]{10,})"), 1),
    ("stripe-secret-key", re.compile(r"\b((?:sk|rk)_live_[A-Za-z0-9]{16,})\b"), 1),
    ("google-api-key", re.compile(r"\b(AIza[0-9A-Za-z_\-]{35})"), 1),
    ("private-key-block", re.compile(r"(-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY(?: BLOCK)?-----)"), 1),
    ("jwt", re.compile(r"\b(eyJ[A-Za-z0-9_\-]{8,}\.eyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,})"), 1),
    ("url-credentials", re.compile(r"\b[a-z][a-z0-9+.\-]{1,20}://[^\s:/@'\"]+:([^\s:/@'\"]{3,})@[^\s'\"]+", re.I), 1),
]

ASSIGNMENT = re.compile(
    r"(?i)\b[\w.\-]*(?:api[_\-]?key|secret|token|passw(?:or)?d|pwd|credential|private[_\-]?key|access[_\-]?key)[\w.\-]*"
    r"[\"']?\s*(?::|=|:=|=>)\s*"
    r"(?:\"([^\"\s]{8,})\"|'([^'\s]{8,})'|([^\s\"'#,;(){}\[\]<>]{8,}))"
)
PLACEHOLDER = re.compile(
    r"(?i)^(\$\{?|\{|%\(|<|\*+$|x{4,}|\.{3})|changeme|change_me|example|placeholder|dummy|redacted|your[_\-]|"
    r"^(true|false|null|none|undefined)$|^(os\.|process\.env|env\.|settings\.|config\.|self\.|getenv)"
)
ENTROPY_MIN = 3.0


def shannon_entropy(value):
    """Bits of entropy per character of ``value``."""
    if not value:
        return 0.0
    counts = {}
    for ch in value:
        counts[ch] = counts.get(ch, 0) + 1
    n = len(value)
    return -sum(c / n * math.log2(c / n) for c in counts.values())


def fingerprint(value):
    """Redacted identifier: at most 4 leading chars (never more than a quarter) plus length."""
    shown = min(4, len(value) // 4)
    return f"{value[:shown]}...(len={len(value)})"


IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z_]*(\.[A-Za-z_]+)*$")
SNAKE_WORDS = re.compile(r"^[a-z]+(_[a-z]+)+$")


def _looks_like_secret_value(value, quoted=True):
    if not quoted and IDENTIFIER.match(value):
        return False  # variable, constant or attribute reference such as max_tokens or settings.KEY
    if SNAKE_WORDS.match(value):
        return False  # enum-like literal such as "access_token"
    if PLACEHOLDER.search(value):
        return False
    if len(set(value)) < 4:
        return False
    return shannon_entropy(value) >= ENTROPY_MIN


def scan_text(text):
    """Return list of (line_no, rule_id, fingerprint) for ``text``. Never returns raw values."""
    findings = []
    for line_no, line in enumerate(text.splitlines(), start=1):
        if ALLOW_PRAGMA in line:
            continue
        spans = []
        for rule_id, regex, group in RULES:
            for m in regex.finditer(line):
                value = m.group(group)
                if rule_id == "url-credentials" and PLACEHOLDER.search(value):
                    continue
                findings.append((line_no, rule_id, fingerprint(value)))
                spans.append(m.span())
        for m in ASSIGNMENT.finditer(line):
            if any(s <= m.start() < e or s < m.end() <= e for s, e in spans):
                continue
            value = m.group(1) or m.group(2) or m.group(3)
            if _looks_like_secret_value(value, quoted=m.group(3) is None):
                findings.append((line_no, "generic-secret-assignment", fingerprint(value)))
    return findings


def is_binary(path):
    try:
        with open(path, "rb") as fh:
            return b"\0" in fh.read(8192)
    except OSError:
        return True


def iter_files(paths):
    for root in paths:
        if os.path.isfile(root):
            yield root
            continue
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
            for name in sorted(filenames):
                yield os.path.join(dirpath, name)


def scan_paths(paths):
    """Return list of (path, line_no, rule_id, fingerprint) across files and directories."""
    results = []
    for path in iter_files(paths):
        try:
            if os.path.islink(path) or os.path.getsize(path) > MAX_BYTES or is_binary(path):
                continue
            with open(path, encoding="utf-8", errors="replace") as fh:
                text = fh.read()
        except OSError:
            continue
        for line_no, rule_id, fp in scan_text(text):
            results.append((path, line_no, rule_id, fp))
    return results


def main(argv):
    if not argv:
        print(__doc__.strip())
        return 2
    missing = [p for p in argv if not os.path.exists(p)]
    if missing:
        print(f"path not found: {', '.join(missing)}")
        return 2
    results = scan_paths(argv)
    for path, line_no, rule_id, fp in results:
        print(f"{path}:{line_no}: [{rule_id}] {fp}")
    print(f"{len(results)} finding(s). Heuristic only: confirm each, and rotate any real credential before cleanup.")
    return 1 if results else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
