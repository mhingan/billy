import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills/architecture-system-design/architecture-decision-records/scripts/lint_adrs.py"
spec = importlib.util.spec_from_file_location("lint_adrs", SCRIPT)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def rules(files):
    return {(f[0], f[1]) for f in mod.lint(files)}


CLEAN = {
    "README.md": "Index: [first](0001-record-decisions.md), [db](0002-use-postgres.md)",
    "adr-template.md": "# Title\n\n## Status\n\n{proposed}",
    "0001-record-decisions.md": "# Record decisions\n\n## Status\n\nAccepted\n",
    "0002-use-postgres.md": "---\nstatus: superseded\n---\n# Use Postgres\n\nSuperseded by [ADR-0003](0003-use-aurora.md)\n",
    "0003-use-aurora.md": "# Use Aurora\n\n* Status: accepted\n\nSupersedes [ADR-0002](0002-use-postgres.md)\n",
}


class LintAdrsTest(unittest.TestCase):
    def test_clean_directory_has_no_findings(self):
        self.assertEqual(mod.lint(CLEAN), [])

    def test_status_formats(self):
        self.assertEqual(mod.parse_status("## Status\n\n**Proposed**\n"), "proposed")
        self.assertEqual(mod.parse_status("- Status: Superseded by ADR-0009"), "superseded")
        self.assertIsNone(mod.parse_status("# Title\n\nNo status here."))

    def test_gap_missing_status_and_duplicate(self):
        files = {
            "0001-a.md": "# A\n",
            "0003-b.md": "Status: accepted",
            "0003-c.md": "Status: accepted",
        }
        found = rules(files)
        self.assertIn(("0001-a.md", "missing-status"), found)
        self.assertIn(("-", "numbering-gap"), found)
        self.assertIn(("0003-b.md", "duplicate-number"), found)

    def test_supersession_problems(self):
        files = {
            "0001-old.md": "Status: accepted",
            "0002-new.md": "Status: accepted\n\nSupersedes [ADR-0001](0001-old.md)",
            "0003-orphan.md": "Status: superseded",
            "0004-ghost.md": "Status: superseded\n\nSuperseded by ADR-0042",
        }
        found = rules(files)
        self.assertIn(("0001-old.md", "one-sided-supersession"), found)
        self.assertIn(("0003-orphan.md", "superseded-without-successor"), found)
        self.assertIn(("0004-ghost.md", "dangling-supersession"), found)

    def test_unknown_status_and_broken_link(self):
        files = {"0001-a.md": "Status: approved\n\nSee [b](0002-missing.md)"}
        found = rules(files)
        self.assertIn(("0001-a.md", "unknown-status"), found)
        self.assertIn(("0001-a.md", "broken-link"), found)


if __name__ == "__main__":
    unittest.main()
