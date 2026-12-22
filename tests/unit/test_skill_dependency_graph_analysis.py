import importlib.util
import io
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills/architecture-system-design/dependency-graph-analysis/scripts/import_graph.py"
spec = importlib.util.spec_from_file_location("import_graph", SCRIPT)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def write_tree(base, files):
    for rel, text in files.items():
        path = os.path.join(base, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)


class ImportGraphTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def run_main(self, *args):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = mod.main([self.root, *args])
        return code, buf.getvalue()

    def test_detects_cycle_via_relative_and_absolute_imports(self):
        write_tree(self.root, {
            "app/__init__.py": "",
            "app/a.py": "from . import b\n",
            "app/b.py": "import app.c\n",
            "app/c.py": "from app.a import thing\n",
            "app/d.py": "import os, json\nfrom app import a\n",
        })
        graph, errors = mod.build_graph(self.root)
        self.assertEqual(errors, [])
        self.assertEqual(graph["app.d"], {"app.a"})
        self.assertEqual(mod.find_cycles(graph), [["app.a", "app.b", "app.c"]])
        code, out = self.run_main()
        self.assertEqual(code, 1)
        self.assertIn("cycle (3)", out)

    def test_acyclic_tree_is_clean(self):
        write_tree(self.root, {
            "app/__init__.py": "",
            "app/domain/__init__.py": "",
            "app/domain/orders.py": "import dataclasses\n",
            "app/api.py": "from app.domain.orders import Order\n",
        })
        code, out = self.run_main("--layers", "app.api,app.domain")
        self.assertEqual(code, 0, out)
        self.assertIn("0 cycle(s), 0 violation(s)", out)

    def test_forbidden_rule_and_layers(self):
        write_tree(self.root, {
            "app/__init__.py": "",
            "app/domain/__init__.py": "",
            "app/domain/orders.py": "from app.infra.db import session\n",
            "app/infra/__init__.py": "",
            "app/infra/db.py": "",
        })
        graph, _ = mod.build_graph(self.root)
        found = mod.check_forbidden(graph, [("app.domain", "app.infra")])
        self.assertEqual([(s, d) for s, d, _ in found], [("app.domain.orders", "app.infra.db")])
        self.assertEqual(mod.check_forbidden(graph, mod.layer_rules(["app.domain", "app.infra"])), [])
        self.assertEqual(len(mod.check_forbidden(graph, mod.layer_rules(["app.infra", "app.domain"]))), 1)
        code, out = self.run_main("--forbid", "app.domain=app.infra")
        self.assertEqual(code, 1)
        self.assertIn("layer violation: app.domain.orders imports app.infra.db", out)

    def test_prefix_match_is_on_dotted_boundaries(self):
        write_tree(self.root, {
            "app/__init__.py": "",
            "app/domain.py": "import app.domainx\n",
            "app/domainx.py": "",
        })
        graph, _ = mod.build_graph(self.root)
        self.assertEqual(mod.check_forbidden(graph, [("app.domainx", "app.domain")]), [])
        self.assertEqual(len(mod.check_forbidden(graph, [("app.domain", "app.domainx")])), 1)

    def test_type_checking_exclusion_and_syntax_error(self):
        write_tree(self.root, {
            "pkg/__init__.py": "",
            "pkg/a.py": "from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n    from pkg import b\n",
            "pkg/b.py": "from pkg import a\n",
            "pkg/broken.py": "def (:\n",
        })
        graph, errors = mod.build_graph(self.root)
        self.assertEqual(len(mod.find_cycles(graph)), 1)
        self.assertEqual(len(errors), 1)
        graph, _ = mod.build_graph(self.root, exclude_type_checking=True)
        self.assertEqual(mod.find_cycles(graph), [])

    def test_metrics(self):
        graph = {"a": {"b"}, "b": set(), "c": {"b"}, "d": set()}
        m = mod.metrics(graph)
        self.assertEqual(m["b"], (2, 0, 0.0))
        self.assertEqual(m["a"], (0, 1, 1.0))
        self.assertEqual(m["d"], (0, 0, None))

    def test_tarjan_handles_deep_chain_without_recursion_error(self):
        n = 5000
        graph = {f"m{i}": {f"m{i + 1}"} for i in range(n)}
        graph[f"m{n}"] = {"m0"}
        self.assertEqual(len(mod.find_cycles(graph)[0]), n + 1)

    def test_bad_rule_is_usage_error(self):
        with self.assertRaises(SystemExit):
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                mod.main([self.root, "--forbid", "nope"])


if __name__ == "__main__":
    unittest.main()
