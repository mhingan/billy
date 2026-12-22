import contextlib
import importlib.util
import io
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills/devops-release/ci-pipeline-optimization/scripts/gha_audit.py"
spec = importlib.util.spec_from_file_location("gha_audit", SCRIPT)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

SHA = "b4ffde65f46336ab88eb53be808477a3936bae11"

CLEAN = f"""name: ci
on:
  pull_request:
permissions:
  contents: read
jobs:
  test:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - uses: actions/checkout@{SHA} # v4
      - uses: ./.github/actions/setup
      - name: echo title safely
        env:
          TITLE: ${{{{ github.event.pull_request.title }}}}
        run: |
          echo "$TITLE"
          make test
  call:
    uses: org/repo/.github/workflows/reusable.yml@{SHA}
"""

BAD = """name: bad
on:
  pull_request_target:
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: docker://alpine:3
      - run: echo "${{ github.event.issue.title }}"
      - name: multi
        run: |
          echo start
          echo "${{ github.event.pull_request.head.ref }}"
      - name: after block
        with:
          note: ${{ github.event.number }}
"""


def ids(text):
    return [f[0] for f in mod.audit(text)]


class GhaAuditTest(unittest.TestCase):
    def test_clean_workflow_has_no_findings(self):
        self.assertEqual(mod.audit(CLEAN), [])

    def test_bad_workflow_flags_each_rule(self):
        found = ids(BAD)
        for rule in ("missing-permissions", "pull-request-target", "missing-timeout"):
            self.assertIn(rule, found)
        self.assertEqual(found.count("unpinned-action"), 2)
        self.assertEqual(found.count("event-in-run"), 2)  # not the `with:` outside run

    def test_pin_rules(self):
        self.assertTrue(mod.check_uses(f"actions/setup-node@{SHA}"))
        self.assertTrue(mod.check_uses("./local"))
        self.assertTrue(mod.check_uses("docker://alpine@sha256:" + "a" * 64))
        self.assertFalse(mod.check_uses("actions/setup-node@v4"))
        self.assertFalse(mod.check_uses("actions/setup-node@" + SHA[:7]))
        self.assertFalse(mod.check_uses("actions/setup-node"))

    def test_comments_ignored(self):
        text = CLEAN + "# on: pull_request_target\n#      - uses: foo/bar@main\n"
        self.assertEqual(mod.audit(text), [])

    def test_main_on_temp_repo(self):
        with tempfile.TemporaryDirectory() as tmp:
            wf = Path(tmp) / ".github" / "workflows"
            wf.mkdir(parents=True)
            (wf / "clean.yml").write_text(CLEAN, encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(mod.main([tmp]), 0)
            (wf / "bad.yaml").write_text(BAD, encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(mod.main([tmp]), 1)
            self.assertIn("bad.yaml:3: [pull-request-target]", out.getvalue())

    def test_main_no_files(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(mod.main([tmp]), 2)


if __name__ == "__main__":
    unittest.main()
