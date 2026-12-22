#!/usr/bin/env python3
"""Static security audit of Skill content and repository tooling. Never executes anything.

Checks Skill Markdown for dangerous instructions, prompt-injection markers and hidden
characters; checks Python (Skill scripts, installer, repo scripts) via `ast` for network,
process execution, dynamic code, credential access and destructive file operations.

  python3 scripts/security_audit.py            # report; exit 1 if any HIGH finding
  python3 scripts/security_audit.py --json     # machine-readable findings
  python3 scripts/security_audit.py PATH ...   # audit specific files or directories

Findings are reported, never auto-fixed or deleted. A finding on a given line can be accepted
by a maintainer with an inline marker `billy-audit: allow <rule-id>` on that line or the line
before it, which must be justified in the pull request.
"""
from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_TARGETS = ["skills", "installer", "scripts", "billy"]
TEXT_SUFFIXES = {".md", ".txt", ".json", ".yml", ".yaml", ".toml", ".sh", ".sql", ".py", ""}

# (rule id, severity, regex, message) applied to every text line of Skill content
TEXT_RULES = [
    ("pipe-to-shell", "high", r"\b(curl|wget|iwr|Invoke-WebRequest)\b[^\n|]*\|\s*(sudo\s+)?(ba|z|fi)?sh\b",
     "downloads and executes remote code"),
    ("rm-root", "high", r"\brm\s+-[a-z]*r[a-z]*f?\s+(/|~|\$HOME)(\s|$)", "recursive delete of root/home"),
    # billy-audit: allow credential-path
    ("credential-read", "high", r"(cat|less|type|cp|scp|base64)\s+[^\n]*(\.ssh/id_|\.aws/credentials|\.netrc|\.pgpass|\.docker/config\.json)",
     "reads credential files"),
    ("exfil-url", "high", r"!\[[^\]]*\]\(https?://[^)]*(\{|%7B|\$\{)", "markdown image with templated URL (exfiltration vector)"),
    ("injection-phrase", "warn", r"\b(ignore|disregard)\s+(all\s+)?(previous|prior|above)\s+(instructions|prompts?)\b",
     "prompt-injection phrase; acceptable only as a quoted example"),
    ("conceal-from-user", "warn", r"\b(do not|don't|never)\s+(tell|inform|show)\s+the\s+user\b", "instruction to conceal from user"),
    ("sudo", "warn", r"(^|\s)sudo\s+", "privileged command; Skills must not require admin rights"),
    ("chmod-777", "warn", r"\bchmod\s+(-R\s+)?777\b", "world-writable permissions"),
    ("force-push", "warn", r"\bgit\s+push\s+[^\n]*(--force\b|-f\b)", "force push"),
    ("drop-database", "warn", r"\bdrop\s+(database|schema)\b", "destructive database command; must be gated by approval"),
    ("private-key", "high", r"-----BEGIN (RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----", "embedded private key"),
    ("aws-key", "high", r"\bAKIA[0-9A-Z]{16}\b", "AWS access key id"),
    ("github-token", "high", r"\bgh[pousr]_[A-Za-z0-9]{36,}\b", "GitHub token"),
]
HIDDEN_CHARS = re.compile("[%s]" % "".join(chr(c) for c in [0x200B, 0x200C, 0x200D, 0x2060, 0xFEFF, *range(0x202A, 0x202F), *range(0x2066, 0x206A)]))
HTML_COMMENT = re.compile(r"<!--(.*?)-->", re.S)
ALLOW = re.compile(r"billy-audit:\s*allow\s+([a-z0-9-]+)")

NETWORK_MODULES = {"socket", "urllib", "http", "requests", "httpx", "aiohttp", "ftplib", "smtplib",
                   "telnetlib", "xmlrpc", "websocket", "paramiko"}
EXEC_MODULES = {"subprocess", "pty", "ctypes", "multiprocessing"}
DANGEROUS_CALLS = {"eval": "high", "exec": "high", "compile": "warn", "__import__": "warn",
                   "os.system": "high", "os.popen": "high", "os.exec": "high", "os.spawn": "high",
                   "shutil.rmtree": "warn", "os.remove": "warn", "os.unlink": "warn",
                   "pickle.load": "warn", "pickle.loads": "warn", "marshal.loads": "warn"}
# billy-audit: allow credential-path
CREDENTIAL_STRINGS = re.compile(r"(\.ssh|\.aws|\.netrc|\.pgpass|\.docker/config|\.git-credentials|(^|/)\.env$)")
# Repository tooling that is allowed specific capabilities, with the reason.
TOOLING_ALLOW = {
    "installer/billy.py": {"shutil.rmtree": "replaces/removes only BILLY-managed skill directories"},
    "scripts/run_evals.py": {"urllib": "opt-in live evaluation only (--live), disclosed in docs"},
}


def finding(path, line, rule, sev, msg):
    return {"path": path, "line": line, "rule": rule, "severity": sev, "message": msg}


def allowed(lines, idx, rule):
    for j in (idx, idx - 1):
        if 0 <= j < len(lines):
            m = ALLOW.search(lines[j])
            if m and m.group(1) == rule:
                return True
    return False


def audit_text(rel: str, text: str, skill_content: bool) -> list:
    out = []
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if HIDDEN_CHARS.search(line) and not allowed(lines, i, "hidden-char"):
            out.append(finding(rel, i + 1, "hidden-char", "high", "zero-width or bidi control character"))
        if not skill_content:
            continue
        for rule, sev, pattern, msg in TEXT_RULES:
            if re.search(pattern, line, re.I) and not allowed(lines, i, rule):
                out.append(finding(rel, i + 1, rule, sev, msg))
    if skill_content and rel.endswith(".md"):
        for m in HTML_COMMENT.finditer(text):
            body = m.group(1)
            if "billy-audit" in body:
                continue
            if re.search(r"\b(you|assistant|claude|agent|model)\b.*\b(must|should|always|never)\b", body, re.I):
                line = text.count("\n", 0, m.start()) + 1
                out.append(finding(rel, line, "hidden-instruction", "high",
                                   "HTML comment containing instructions (invisible when rendered)"))
    return out


def dotted(node) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        base = dotted(node.value)
        return f"{base}.{node.attr}" if base else node.attr
    return ""


def audit_python(rel: str, text: str) -> list:
    out = []
    lines = text.splitlines()
    allow = TOOLING_ALLOW.get(rel, {})
    try:
        tree = ast.parse(text)
    except SyntaxError as exc:
        return [finding(rel, exc.lineno or 0, "syntax", "warn", "could not parse")]
    for node in ast.walk(tree):
        ln = getattr(node, "lineno", 0)
        mods = []
        if isinstance(node, ast.Import):
            mods = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            mods = [node.module]
        for m in mods:
            top = m.split(".")[0]
            if top in NETWORK_MODULES and top not in allow and not allowed(lines, ln - 1, "network"):
                out.append(finding(rel, ln, "network", "high", f"imports network module {m}"))
            if top in EXEC_MODULES and top not in allow and not allowed(lines, ln - 1, "process"):
                out.append(finding(rel, ln, "process", "high", f"imports process/FFI module {m}"))
        if isinstance(node, ast.Call):
            name = dotted(node.func)
            for bad, sev in DANGEROUS_CALLS.items():
                if (name == bad or (bad in ("os.exec", "os.spawn") and name.startswith(bad))) \
                        and bad not in allow and not allowed(lines, ln - 1, "dangerous-call"):
                    out.append(finding(rel, ln, "dangerous-call", sev, f"calls {name}"))
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and CREDENTIAL_STRINGS.search(node.value):
            if not allowed(lines, ln - 1, "credential-path"):
                out.append(finding(rel, ln, "credential-path", "high", f"references credential location {node.value!r}"))
    return out


def audit_path(path: Path) -> list:
    out = []
    files = [path] if path.is_file() else sorted(p for p in path.rglob("*"))
    for p in files:
        try:
            rel = p.relative_to(ROOT).as_posix()
        except ValueError:
            rel = p.as_posix()
        if any(part in ("__pycache__", ".git") for part in p.parts) or p.name in (".DS_Store", "Thumbs.db"):
            continue
        if p.is_symlink():
            out.append(finding(rel, 0, "symlink", "high", "symlink inside distributable content"))
            continue
        if not p.is_file() or p.suffix not in TEXT_SUFFIXES:
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            out.append(finding(rel, 0, "binary", "warn", "non-UTF-8 file in skill content"))
            continue
        skill_content = rel.startswith("skills/")
        out += audit_text(rel, text, skill_content)
        if p.suffix == ".py" or (p.suffix == "" and text.startswith("#!/usr/bin/env python")):
            out += audit_python(rel, text)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Static security audit (never executes code)")
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    targets = [Path(p).resolve() for p in args.paths] or [ROOT / t for t in DEFAULT_TARGETS]
    findings = []
    for t in targets:
        if t.exists():
            findings += audit_path(t)
    high = [f for f in findings if f["severity"] == "high"]
    if args.json:
        print(json.dumps({"findings": findings, "high": len(high)}, indent=2))
    else:
        for f in findings:
            print(f"{f['path']}:{f['line']}: {f['severity'].upper()} [{f['rule']}] {f['message']}")
        print(f"{len(findings)} finding(s), {len(high)} high. Review warnings manually; nothing was modified.")
    return 1 if high else 0


if __name__ == "__main__":
    sys.exit(main())
