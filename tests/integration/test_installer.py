"""End-to-end installer tests against a temporary skills directory and a fixture repository."""
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "installer"))
import billy  # noqa: E402

SKILL = "database-schema-evolution"


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        rc = billy.main(list(argv))
    return rc, out.getvalue() + err.getvalue()


class InstallerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.target = self.tmp / "skills"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def t(self, *argv):
        return run(*argv, "--target", str(self.target))

    def test_install_single_skill_copies_only_that_skill(self):
        rc, out = self.t("install", SKILL)
        self.assertEqual(rc, 0, out)
        installed = sorted(p.name for p in self.target.iterdir())
        self.assertEqual(installed, [".billy", SKILL])
        src = ROOT / "skills/backend-api-data" / SKILL
        expected = sorted(p.relative_to(src).as_posix() for p in src.rglob("*")
                          if p.is_file() and "__pycache__" not in p.parts and p.name != ".DS_Store")
        got = sorted(p.relative_to(self.target / SKILL).as_posix() for p in (self.target / SKILL).rglob("*") if p.is_file())
        self.assertEqual(got, expected)
        reg = json.loads((self.target / ".billy/registry.json").read_text())
        self.assertEqual(list(reg["skills"]), [SKILL])

    def test_dry_run_changes_nothing(self):
        rc, out = self.t("install", SKILL, "--dry-run")
        self.assertEqual(rc, 0)
        self.assertIn("Dry run", out)
        self.assertFalse(self.target.exists())

    def test_reinstall_is_noop_and_modified_copy_is_protected(self):
        self.t("install", SKILL)
        rc, out = self.t("install", SKILL)
        self.assertIn("= current", out)
        skill_md = self.target / SKILL / "SKILL.md"
        skill_md.write_text(skill_md.read_text() + "\nlocal note\n")
        rc, out = self.t("install", SKILL)
        self.assertEqual(rc, 1)
        self.assertIn("local note", skill_md.read_text())
        rc, out = self.t("install", SKILL, "--force", "--yes")
        self.assertEqual(rc, 0, out)
        self.assertNotIn("local note", skill_md.read_text())
        backups = list((self.target / ".billy/backups").iterdir())
        self.assertEqual(len(backups), 1)
        self.assertIn("local note", (backups[0] / "SKILL.md").read_text())

    def test_force_without_confirmation_is_refused_non_interactively(self):
        self.t("install", SKILL)
        (self.target / SKILL / "SKILL.md").write_text("mine")
        rc, out = self.t("install", SKILL, "--force")  # stdin is not a TTY under unittest
        self.assertEqual((self.target / SKILL / "SKILL.md").read_text(), "mine")

    def test_unmanaged_existing_directory_is_not_overwritten(self):
        (self.target / SKILL).mkdir(parents=True)
        (self.target / SKILL / "SKILL.md").write_text("someone else's skill")
        rc, out = self.t("install", SKILL)
        self.assertEqual(rc, 1)
        self.assertIn("not managed by BILLY", out)
        self.assertEqual((self.target / SKILL / "SKILL.md").read_text(), "someone else's skill")

    def test_remove_only_managed_files_and_preserves_others(self):
        (self.target / "other-skill").mkdir(parents=True)
        (self.target / "other-skill" / "SKILL.md").write_text("x")
        self.t("install", SKILL)
        (self.target / SKILL / "my-notes.md").write_text("keep me")
        rc, out = self.t("remove", SKILL)
        self.assertEqual(rc, 0, out)
        self.assertEqual([p.name for p in (self.target / SKILL).iterdir()], ["my-notes.md"])
        self.assertTrue((self.target / "other-skill" / "SKILL.md").exists())
        rc, out = self.t("remove", "other-skill")
        self.assertEqual(rc, 1)
        self.assertTrue((self.target / "other-skill" / "SKILL.md").exists())

    def test_planned_unknown_and_invalid_ids_are_rejected(self):
        for sid, msg in [("requirements-elicitation", "planned"), ("nope-not-real", "unknown"),
                         ("../evil", "unknown")]:
            rc, out = self.t("install", sid)
            self.assertEqual(rc, 2, out)
            self.assertIn(msg, out)
        self.assertFalse(self.target.exists())

    def test_symlinked_destination_is_refused(self):
        self.target.mkdir(parents=True)
        elsewhere = self.tmp / "elsewhere"
        elsewhere.mkdir()
        os.symlink(elsewhere, self.target / SKILL)
        rc, out = self.t("install", SKILL)
        self.assertEqual(rc, 2)
        self.assertIn("symlink", out)
        self.assertEqual(list(elsewhere.iterdir()), [])

    def test_symlink_inside_source_skill_is_refused(self):
        fake = self.tmp / "repo"
        shutil.copytree(ROOT / "catalog", fake / "catalog")
        shutil.copy(ROOT / "branding.json", fake)
        sdir = fake / "skills/backend-api-data" / SKILL
        shutil.copytree(ROOT / "skills/backend-api-data" / SKILL, sdir)
        os.symlink("/etc/hosts", sdir / "references" / "hosts.md")
        rc, out = run("--source", str(fake), "install", SKILL, "--target", str(self.target))
        self.assertEqual(rc, 2)
        self.assertIn("symlink", out)
        self.assertFalse((self.target / SKILL).exists())

    def test_category_and_all_require_explicit_selection(self):
        rc, out = self.t("install")
        self.assertEqual(rc, 2)
        rc, out = self.t("install", "--category", "backend-api-data", "--dry-run")
        self.assertEqual(rc, 0)
        self.assertIn(SKILL, out)
        rc, out = self.t("install", "--all", "--yes")
        self.assertEqual(rc, 0, out)
        n = len([p for p in self.target.iterdir() if p.name != ".billy"])
        self.assertEqual(n, len(billy.discover_skills(ROOT)))

    def test_update_reinstalls_changed_source(self):
        self.t("install", SKILL)
        reg_file = self.target / ".billy/registry.json"
        reg = json.loads(reg_file.read_text())
        # simulate an older installed version whose file differs from source, unmodified locally
        f = self.target / SKILL / "README.md"
        f.write_text("old")
        reg["skills"][SKILL]["files"]["README.md"] = billy.sha256(f)
        reg["skills"][SKILL]["version"] = "0.0.1"
        reg_file.write_text(json.dumps(reg))
        rc, out = self.t("update")
        self.assertEqual(rc, 0, out)
        self.assertIn("~ update", out)
        self.assertNotEqual((self.target / SKILL / "README.md").read_text(), "old")

    def test_project_scope_refuses_billy_repo_itself(self):
        rc, out = run("install", SKILL, "--scope", "project", "--project-dir", str(ROOT), "--dry-run")
        self.assertEqual(rc, 2)
        self.assertIn("refusing", out)

    def test_project_scope_target(self):
        proj = self.tmp / "proj"
        proj.mkdir()
        rc, out = run("install", SKILL, "--scope", "project", "--project-dir", str(proj))
        self.assertEqual(rc, 0, out)
        self.assertTrue((proj / ".claude/skills" / SKILL / "SKILL.md").is_file())

    def test_list_search_info(self):
        rc, out = run("list", "--tag", "postgresql")
        self.assertIn(SKILL, out)
        rc, out = run("search", "zero-downtime")
        self.assertEqual(rc, 0)
        self.assertIn(SKILL, out)
        rc, out = run("info", SKILL)
        self.assertIn("npx skills add", out)
        rc, out = run("list", "--planned", "--status", "planned")
        self.assertIn("requirements-elicitation", out)


if __name__ == "__main__":
    unittest.main()
