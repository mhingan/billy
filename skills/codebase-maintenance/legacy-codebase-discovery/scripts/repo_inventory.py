#!/usr/bin/env python3
"""Read-only inventory of a source tree for legacy-codebase reconnaissance.

Reports file counts and line counts by extension, detected build/dependency
manifests, container and CI configs, the largest files, and test locations.
Skips VCS metadata, dependency caches and virtualenvs; never follows symlinks,
never writes files, never runs subprocesses or touches the network.

Usage:
  python3 repo_inventory.py [ROOT] [--top N] [--json]

Git churn is intentionally not computed here. Run it yourself, e.g.:
  git log --format= --name-only | sort | uniq -c | sort -rn | head -50

Exit codes: 0 inventory printed, 2 ROOT is not a readable directory.
"""
import argparse
import fnmatch
import json
import os
import sys

SKIP_DIRS = {
    ".git", ".hg", ".svn", "node_modules", "bower_components", ".venv", "venv", "env",
    "__pycache__", ".tox", ".nox", ".mypy_cache", ".pytest_cache", ".ruff_cache",
    ".gradle", ".idea", ".vscode", ".terraform", ".next", ".nuxt", ".cache",
    "site-packages", ".eggs",
}
# Build output directories: skipped, but reported so the user knows they exist.
OUTPUT_DIRS = {"dist", "build", "target", "out", "obj", "coverage", "htmlcov"}

MANIFESTS = [
    ("node", ["package.json"]), ("node-lock", ["package-lock.json", "yarn.lock", "pnpm-lock.yaml", "bun.lockb"]),
    ("python", ["pyproject.toml", "setup.py", "setup.cfg", "Pipfile", "requirements*.txt", "environment.yml"]),
    ("python-lock", ["poetry.lock", "uv.lock", "Pipfile.lock"]),
    ("go", ["go.mod"]), ("rust", ["Cargo.toml"]),
    ("java-maven", ["pom.xml"]), ("java-gradle", ["build.gradle", "build.gradle.kts", "settings.gradle", "settings.gradle.kts"]),
    ("java-ant", ["build.xml"]), ("dotnet", ["*.csproj", "*.fsproj", "*.vbproj", "*.sln", "packages.config"]),
    ("ruby", ["Gemfile", "*.gemspec"]), ("php", ["composer.json"]), ("elixir", ["mix.exs"]),
    ("swift", ["Package.swift", "Podfile"]), ("dart", ["pubspec.yaml"]),
    ("c-cpp", ["CMakeLists.txt", "Makefile", "makefile", "GNUmakefile", "configure.ac", "meson.build", "conanfile.*", "vcpkg.json"]),
    ("bazel", ["WORKSPACE", "WORKSPACE.bazel", "MODULE.bazel", "BUILD", "BUILD.bazel"]),
    ("container", ["Dockerfile", "Dockerfile.*", "*.Dockerfile", "Containerfile",
                   "docker-compose*.yml", "docker-compose*.yaml", "compose.yml", "compose.yaml"]),
    ("process", ["Procfile", "Taskfile.yml", "justfile", "Justfile"]),
    ("iac", ["*.tf", "Chart.yaml", "kustomization.yaml", "serverless.yml", "template.yaml", "cdk.json", "Pulumi.yaml"]),
    ("env-template", [".env.example", ".env.sample", ".env.template"]),
]
CI_FILES = [".gitlab-ci.yml", "Jenkinsfile", ".travis.yml", "azure-pipelines.yml",
            "bitbucket-pipelines.yml", "cloudbuild.yaml", ".drone.yml", "appveyor.yml"]
CI_DIRS = [(".github", "workflows"), (".circleci", None), (".buildkite", None)]
TEST_DIR_NAMES = {"test", "tests", "__tests__", "spec", "specs", "testing", "e2e", "integration_tests"}
TEST_FILE_PATTERNS = ["test_*.py", "*_test.py", "*_test.go", "*.test.*", "*.spec.*",
                      "*Test.java", "*Tests.java", "*Test.kt", "*Tests.cs", "*_spec.rb"]


def _match(name, patterns):
    return any(fnmatch.fnmatchcase(name, p) for p in patterns)


def classify_manifest(name):
    """Return the ecosystem label for a manifest filename, or None."""
    for label, patterns in MANIFESTS:
        if _match(name, patterns):
            return label
    return None


def is_test_file(name):
    return _match(name, TEST_FILE_PATTERNS)


def count_lines(path, chunk=1 << 16):
    """Return (lines, is_binary). Binary = NUL byte in the first chunk."""
    lines, first = 0, True
    with open(path, "rb") as fh:
        while True:
            block = fh.read(chunk)
            if not block:
                break
            if first and b"\0" in block:
                return 0, True
            first = False
            lines += block.count(b"\n")
            last = block
        if not first and not last.endswith(b"\n"):
            lines += 1
    return lines, False


def _is_venv(dirpath):
    return os.path.isfile(os.path.join(dirpath, "pyvenv.cfg"))


def _is_ci_path(name, parts):
    if name in CI_FILES:
        return True
    for top_dir, sub in CI_DIRS:
        if parts and parts[0] == top_dir and (sub is None or (len(parts) > 1 and parts[1] == sub)):
            return True
    return False


def inventory(root, top=15):
    """Walk ROOT read-only and return an inventory dict."""
    root = os.path.abspath(root)
    by_ext, manifests, ci, tests_dirs, skipped, output_dirs = {}, [], [], [], [], []
    files, test_files, unreadable = [], 0, 0
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        rel_dir = os.path.relpath(dirpath, root)
        rel_dir = "" if rel_dir == "." else rel_dir
        keep = []
        for d in sorted(dirnames):
            full = os.path.join(dirpath, d)
            rel = os.path.join(rel_dir, d)
            if os.path.islink(full):
                continue
            if d in SKIP_DIRS or d.endswith(".egg-info") or _is_venv(full):
                skipped.append(rel)
            elif d in OUTPUT_DIRS:
                output_dirs.append(rel)
            else:
                keep.append(d)
                if d.lower() in TEST_DIR_NAMES:
                    tests_dirs.append(rel)
        dirnames[:] = keep
        parts = rel_dir.split(os.sep) if rel_dir else []
        for name in sorted(filenames):
            full = os.path.join(dirpath, name)
            rel = os.path.join(rel_dir, name)
            if os.path.islink(full):
                continue
            label = classify_manifest(name)
            if label:
                manifests.append((label, rel))
            if _is_ci_path(name, parts):
                ci.append(rel)
            if is_test_file(name):
                test_files += 1
            try:
                size = os.path.getsize(full)
                lines, binary = count_lines(full)
            except OSError:
                unreadable += 1
                continue
            ext = os.path.splitext(name)[1].lower() or "(none)"
            e = by_ext.setdefault(ext, {"files": 0, "lines": 0, "bytes": 0, "binary": 0})
            e["files"] += 1
            e["lines"] += lines
            e["bytes"] += size
            e["binary"] += int(binary)
            files.append((size, lines, rel))
    files.sort(key=lambda f: (-f[0], f[2]))
    return {
        "root": root,
        "total_files": len(files),
        "total_lines": sum(f[1] for f in files),
        "by_extension": dict(sorted(by_ext.items(), key=lambda kv: (-kv[1]["lines"], kv[0]))),
        "manifests": sorted(manifests, key=lambda m: (m[0], m[1])),
        "ci_configs": sorted(ci),
        "largest_files": [{"path": p, "bytes": s, "lines": l} for s, l, p in files[:top]],
        "test_dirs": sorted(tests_dirs),
        "test_files": test_files,
        "skipped_dirs": sorted(skipped),
        "build_output_dirs": sorted(output_dirs),
        "unreadable_files": unreadable,
    }


def render(inv):
    out = [f"Inventory of {inv['root']}",
           f"Files: {inv['total_files']}  Lines: {inv['total_lines']}  Unreadable: {inv['unreadable_files']}",
           "", "By extension (files / lines / bytes / binary):"]
    for ext, e in inv["by_extension"].items():
        out.append(f"  {ext:<12} {e['files']:>7} {e['lines']:>10} {e['bytes']:>12} {e['binary']:>5}")
    out += ["", "Manifests and build/deploy files:"]
    out += [f"  [{label}] {path}" for label, path in inv["manifests"]] or ["  none detected"]
    out += ["", "CI configs:"]
    out += [f"  {p}" for p in inv["ci_configs"]] or ["  none detected"]
    out += ["", f"Tests: {inv['test_files']} test-named file(s); test dirs:"]
    out += [f"  {p}" for p in inv["test_dirs"]] or ["  none detected"]
    out += ["", "Largest files (bytes / lines):"]
    out += [f"  {f['bytes']:>12} {f['lines']:>8}  {f['path']}" for f in inv["largest_files"]]
    if inv["build_output_dirs"]:
        out += ["", "Build-output dirs not scanned: " + ", ".join(inv["build_output_dirs"])]
    if inv["skipped_dirs"]:
        out += ["", "Skipped (VCS/deps/venv/cache): " + ", ".join(inv["skipped_dirs"][:30])
                + (" ..." if len(inv["skipped_dirs"]) > 30 else "")]
    out += ["", "Churn is not computed here; run: git log --format= --name-only | sort | uniq -c | sort -rn | head -50"]
    return "\n".join(out)


def main(argv):
    ap = argparse.ArgumentParser(description="Read-only repository inventory.")
    ap.add_argument("root", nargs="?", default=".")
    ap.add_argument("--top", type=int, default=15)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    if not os.path.isdir(args.root):
        print(f"error: not a directory: {args.root}")
        return 2
    inv = inventory(args.root, args.top)
    print(json.dumps(inv, indent=2) if args.json else render(inv))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
