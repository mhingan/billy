#!/usr/bin/env python3
"""Check that relative Markdown links in the repository resolve. Offline: external URLs are not fetched.

  python3 scripts/check_links.py      # exit 1 on broken links
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
SKIP_DIRS = {".git", "node_modules", "eval-results", "__pycache__"}


def broken_links(root: Path = ROOT) -> list:
    out = []
    for md in sorted(root.rglob("*.md")):
        if any(p in SKIP_DIRS for p in md.relative_to(root).parts):
            continue
        text = re.sub(r"```.*?```", "", md.read_text(encoding="utf-8"), flags=re.S)
        for target in LINK.findall(text):
            if re.match(r"^[a-z][a-z0-9+.-]*:", target, re.I) or target.startswith("#"):
                continue
            path = target.split("#", 1)[0]
            if path and not (md.parent / path).exists():
                out.append(f"{md.relative_to(root).as_posix()}: broken link {target}")
    return out


def main() -> int:
    problems = broken_links()
    for p in problems:
        print(p)
    print(f"{len(problems)} broken link(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
