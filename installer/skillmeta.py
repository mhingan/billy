"""Shared, dependency-free helpers: frontmatter parsing, skill discovery, branding.

SKILL.md frontmatter is the single source of truth for implemented Skills.
The parser accepts a strict YAML subset (top-level scalars plus one-level maps)
so that it can run with the standard library only. Anything outside the subset
is rejected rather than guessed.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
KEY_RE = re.compile(r"^[A-Za-z0-9_-]+$")
# Plain YAML scalars that would change meaning or are ambiguous; require quoting instead.
_UNSAFE_PLAIN_START = tuple("&*!|>%@`{}[],'\"#?-")
IGNORED_FILES = {".DS_Store", "Thumbs.db"}
IGNORED_DIRS = {"__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"}
IGNORED_SUFFIXES = (".pyc", ".pyo")


class FrontmatterError(ValueError):
    pass


def _scalar(raw: str, lineno: int):
    v = raw.strip()
    if v == "":
        raise FrontmatterError(f"line {lineno}: empty value")
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        inner = v[1:-1]
        if v[0] == "'":
            if re.search(r"(?<!')'(?!')", inner):
                raise FrontmatterError(f"line {lineno}: unescaped single quote")
            return inner.replace("''", "'")
        if "\\" in inner.replace('\\"', ""):
            raise FrontmatterError(f"line {lineno}: escape sequences are not supported")
        if re.search(r'(?<!\\)"', inner):
            raise FrontmatterError(f"line {lineno}: unescaped double quote")
        return inner.replace('\\"', '"')
    if v.startswith(_UNSAFE_PLAIN_START) or ": " in v or " #" in v or v.endswith(":"):
        raise FrontmatterError(f"line {lineno}: value needs quoting or rewording: {v[:40]!r}")
    if v in ("true", "false"):
        return v == "true"
    return v


def parse_frontmatter(text: str) -> tuple[dict, str]:
    """Return (frontmatter, body). Raises FrontmatterError on anything outside the subset."""
    text = text.replace("\r\n", "\n")
    if not text.startswith("---\n"):
        raise FrontmatterError("file must start with '---' frontmatter delimiter")
    end = text.find("\n---\n", 3)
    if end == -1:
        if text.rstrip().endswith("\n---"):
            end = text.rstrip().rfind("\n---")
        else:
            raise FrontmatterError("missing closing '---' delimiter")
    block, body = text[4:end], text[end + 5:]
    data: dict = {}
    current: dict | None = None
    for lineno, line in enumerate(block.split("\n"), start=2):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if "\t" in line:
            raise FrontmatterError(f"line {lineno}: tabs are not allowed")
        indented = line.startswith(" ")
        if indented:
            if current is None or not line.startswith("  ") or line.startswith("   "):
                raise FrontmatterError(f"line {lineno}: unexpected indentation")
            line = line[2:]
        if ":" not in line:
            raise FrontmatterError(f"line {lineno}: expected 'key: value'")
        key, _, rest = line.partition(":")
        if not KEY_RE.match(key):
            raise FrontmatterError(f"line {lineno}: invalid key {key!r}")
        target = current if indented else data
        if key in target:
            raise FrontmatterError(f"line {lineno}: duplicate key {key!r}")
        if rest.strip() == "":
            if indented:
                raise FrontmatterError(f"line {lineno}: nested maps deeper than one level are not supported")
            current = data[key] = {}
            continue
        if not rest.startswith(" "):
            raise FrontmatterError(f"line {lineno}: missing space after ':'")
        target[key] = _scalar(rest, lineno)
        if not indented:
            current = None
    return data, body


@dataclass
class Skill:
    id: str
    category: str
    path: Path
    frontmatter: dict
    body: str
    errors: list = field(default_factory=list)

    @property
    def meta(self) -> dict:
        m = self.frontmatter.get("metadata")
        return m if isinstance(m, dict) else {}

    @property
    def title(self) -> str:
        return self.meta.get("title", self.id)

    @property
    def description(self) -> str:
        return str(self.frontmatter.get("description", ""))

    @property
    def version(self) -> str:
        return str(self.meta.get("version", "0.0.0"))

    @property
    def status(self) -> str:
        return str(self.meta.get("status", "experimental"))

    @property
    def tags(self) -> list:
        return [t.strip() for t in str(self.meta.get("tags", "")).split(",") if t.strip()]

    @property
    def compatibility(self) -> list:
        return [t.strip() for t in str(self.meta.get("tested-with", "")).split(",") if t.strip()]


def find_repo_root(start: Path | None = None) -> Path:
    """Locate the repository root by looking for branding.json and skills/."""
    here = (start or Path(__file__)).resolve()
    for p in [here, *here.parents]:
        if (p / "branding.json").is_file() and (p / "skills").is_dir():
            return p
    raise FileNotFoundError("could not locate repository root (branding.json + skills/)")


def load_branding(root: Path) -> dict:
    return json.loads((root / "branding.json").read_text(encoding="utf-8"))


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def discover_skills(root: Path) -> list[Skill]:
    """Every skills/<category>/<id>/SKILL.md. Parse errors are attached, not raised."""
    skills = []
    base = root / "skills"
    for skill_md in sorted(base.glob("*/*/SKILL.md")):
        sdir = skill_md.parent
        try:
            fm, body = parse_frontmatter(skill_md.read_text(encoding="utf-8"))
            errors = []
        except (FrontmatterError, UnicodeDecodeError) as exc:
            fm, body, errors = {}, "", [f"frontmatter: {exc}"]
        skills.append(Skill(sdir.name, sdir.parent.name, sdir, fm, body, errors))
    return skills


def iter_skill_files(skill_dir: Path):
    """Yield (relative_posix_path, absolute_path) for installable files. Rejects symlinks."""
    for p in sorted(skill_dir.rglob("*")):
        rel = p.relative_to(skill_dir)
        if any(part in IGNORED_DIRS for part in rel.parts):
            continue
        if p.is_symlink():
            raise ValueError(f"symlink not allowed in skill: {rel.as_posix()}")
        if p.is_dir() or p.name in IGNORED_FILES or p.name.endswith(IGNORED_SUFFIXES):
            continue
        yield rel.as_posix(), p
