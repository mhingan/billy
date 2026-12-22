import importlib.util
import io
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills/codebase-maintenance/legacy-codebase-discovery/scripts/repo_inventory.py"
spec = importlib.util.spec_from_file_location("repo_inventory", SCRIPT)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def write(base, rel, content="", binary=False):
    path = os.path.join(base, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb" if binary else "w", encoding=None if binary else "utf-8") as fh:
        fh.write(content)


class RepoInventoryTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = self._tmp.name
        write(self.root, "package.json", "{}\n")
        write(self.root, "pyproject.toml", "[project]\nname='x'\n")
        write(self.root, "services/api/go.mod", "module x\n")
        write(self.root, "Dockerfile", "FROM scratch\n")
        write(self.root, ".github/workflows/ci.yml", "on: push\n")
        write(self.root, "src/app.py", "a = 1\nb = 2\nc = 3")  # no trailing newline
        write(self.root, "src/big.js", "x\n" * 500)
        write(self.root, "tests/test_app.py", "def test(): pass\n")
        write(self.root, "web/button.spec.ts", "it()\n")
        write(self.root, "img/logo.png", b"\x89PNG\x00\x01\x02", binary=True)
        write(self.root, "node_modules/lib/index.js", "ignored\n" * 1000)
        write(self.root, ".git/config", "[core]\n")
        write(self.root, ".venv/pyvenv.cfg", "home = /x\n")
        write(self.root, "myenv/pyvenv.cfg", "home = /x\n")
        write(self.root, "myenv/lib/site.py", "ignored\n")
        write(self.root, "dist/bundle.js", "ignored\n")

    def tearDown(self):
        self._tmp.cleanup()

    def test_counts_and_skips(self):
        inv = mod.inventory(self.root)
        paths = {f["path"] for f in inv["largest_files"]}
        tops = {p.split(os.sep)[0] for p in paths}
        self.assertFalse(tops & {"node_modules", ".git", ".venv", "myenv", "dist"})
        self.assertEqual(inv["by_extension"][".py"]["lines"], 4)
        self.assertEqual(inv["by_extension"][".js"]["lines"], 500)
        self.assertEqual(inv["by_extension"][".png"]["binary"], 1)
        self.assertIn("node_modules", inv["skipped_dirs"])
        self.assertIn("myenv", inv["skipped_dirs"])
        self.assertIn("dist", inv["build_output_dirs"])
        self.assertEqual(inv["largest_files"][0]["path"], os.path.join("src", "big.js"))

    def test_manifests_ci_and_tests(self):
        inv = mod.inventory(self.root)
        labels = {label for label, _ in inv["manifests"]}
        self.assertTrue({"node", "python", "go", "container"} <= labels)
        self.assertEqual(inv["ci_configs"], [os.path.join(".github", "workflows", "ci.yml")])
        self.assertEqual(inv["test_dirs"], ["tests"])
        self.assertEqual(inv["test_files"], 2)

    def test_classifiers(self):
        self.assertEqual(mod.classify_manifest("requirements-dev.txt"), "python")
        self.assertEqual(mod.classify_manifest("Dockerfile.prod"), "container")
        self.assertEqual(mod.classify_manifest("App.csproj"), "dotnet")
        self.assertIsNone(mod.classify_manifest("main.py"))
        self.assertTrue(mod.is_test_file("OrderServiceTest.java"))
        self.assertFalse(mod.is_test_file("contest.py"))

    def test_is_read_only(self):
        before = sorted(os.path.join(d, f) for d, _, fs in os.walk(self.root) for f in fs)
        with redirect_stdout(io.StringIO()) as buf:
            self.assertEqual(mod.main([self.root, "--json"]), 0)
        after = sorted(os.path.join(d, f) for d, _, fs in os.walk(self.root) for f in fs)
        self.assertEqual(before, after)
        self.assertIn('"total_files"', buf.getvalue())

    def test_bad_root_and_text_render(self):
        with redirect_stdout(io.StringIO()) as buf:
            self.assertEqual(mod.main([os.path.join(self.root, "missing")]), 2)
            self.assertEqual(mod.main([self.root, "--top", "3"]), 0)
        self.assertIn("git log --format= --name-only", buf.getvalue())

    def test_script_has_no_network_or_subprocess(self):
        src = SCRIPT.read_text(encoding="utf-8")
        for banned in ("import subprocess", "import socket", "urllib", "eval(", "exec(", "os.system"):
            self.assertNotIn(banned, src)


if __name__ == "__main__":
    unittest.main()
