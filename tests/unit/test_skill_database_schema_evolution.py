import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills/backend-api-data/database-schema-evolution/scripts/lint_migration.py"
spec = importlib.util.spec_from_file_location("lint_migration", SCRIPT)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def ids(sql):
    return {f[0] for f in mod.lint(sql)}


class LintMigrationTest(unittest.TestCase):
    def test_flags_blocking_index_and_missing_lock_timeout(self):
        found = ids("ALTER TABLE t ADD COLUMN x int; CREATE INDEX i ON t(x);")
        self.assertIn("index-not-concurrent", found)
        self.assertIn("no-lock-timeout", found)

    def test_safe_migration_is_clean(self):
        sql = """SET lock_timeout = '3s';
        ALTER TABLE t ADD COLUMN x int;
        CREATE INDEX CONCURRENTLY i ON t(x);
        ALTER TABLE t ADD CONSTRAINT x_nn CHECK (x IS NOT NULL) NOT VALID;
        ALTER TABLE t ADD CONSTRAINT fk FOREIGN KEY (x) REFERENCES u(id) ON UPDATE CASCADE NOT VALID;
        UPDATE t SET x = 1 WHERE id BETWEEN 1 AND 1000;"""
        self.assertEqual(ids(sql), set())

    def test_unbounded_update_and_drop(self):
        found = ids("UPDATE t SET x = 1; DROP TABLE old;")
        self.assertTrue({"unbounded-update", "drop"} <= found)

    def test_comments_ignored(self):
        self.assertEqual(ids("-- DROP TABLE x;\n/* CREATE INDEX i ON t(x); */"), set())


if __name__ == "__main__":
    unittest.main()
