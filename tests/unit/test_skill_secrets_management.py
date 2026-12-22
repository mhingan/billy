import contextlib
import importlib.util
import io
import os
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills/security-privacy/secrets-management/scripts/scan_secrets.py"
spec = importlib.util.spec_from_file_location("scan_secrets", SCRIPT)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

# Fake credentials are assembled at runtime so this file contains no literal secret pattern.
FAKE_AWS = "AK" + "IA" + "Q7XW3MZP" + "4N8KD2VB"
FAKE_GH = "gh" + "p_" + "aB3dE5fG7hJ9kL1mN3pQ5rS7tU9vW1xY3z" + "A5"
FAKE_PW = "Zq8" + "!vR2" + "#mT9" + "xLp4"
FAKE_PEM = "-----BEGIN " + "RSA PRIVATE" + " KEY-----"


def rules(text):
    return {f[1] for f in mod.scan_text(text)}


class ScanSecretsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def run_main(self, *paths):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = mod.main([str(p) for p in paths])
        return code, out.getvalue()

    def test_detects_known_formats(self):
        text = f"aws = {FAKE_AWS}\ntoken_value: {FAKE_GH}\n{FAKE_PEM}\n"
        found = rules(text)
        self.assertIn("aws-access-key-id", found)
        self.assertIn("github-token", found)
        self.assertIn("private-key-block", found)

    def test_generic_assignment_uses_entropy_and_skips_placeholders(self):
        self.assertIn("generic-secret-assignment", rules(f'DB_PASSWORD = "{FAKE_PW}"'))
        self.assertEqual(rules('password = "changeme123"'), set())
        self.assertEqual(rules('api_key = "${API_KEY}"'), set())
        self.assertEqual(rules("token = os.environ['TOKEN']"), set())
        self.assertEqual(rules('body = {"max_tokens": max_tokens}'), set())
        self.assertEqual(rules('secret = "aaaaaaaaaaaa"'), set())

    def test_url_credentials(self):
        self.assertIn("url-credentials", rules("DSN=postgres://app:" + FAKE_PW + "@db:5432/x"))
        self.assertEqual(rules("DSN=postgres://app:${DB_PASS}@db:5432/x"), set())

    def test_output_never_contains_secret_value(self):
        f = self.dir / "config.env"
        f.write_text(f"AWS_KEY={FAKE_AWS}\nGH={FAKE_GH}\nDB_PASSWORD='{FAKE_PW}'\n", encoding="utf-8")
        code, output = self.run_main(f)
        self.assertEqual(code, 1)
        for secret in (FAKE_AWS, FAKE_GH, FAKE_PW):
            self.assertNotIn(secret, output)
            self.assertNotIn(secret[4:12], output)
        self.assertIn("config.env:1: [aws-access-key-id]", output)
        self.assertIn(f"len={len(FAKE_GH)}", output)

    def test_skips_binary_git_and_allow_pragma(self):
        (self.dir / ".git").mkdir()
        (self.dir / ".git" / "config").write_text(f"k={FAKE_AWS}\n", encoding="utf-8")
        (self.dir / "blob.bin").write_bytes(b"\x00\x01" + FAKE_AWS.encode())
        (self.dir / "doc.md").write_text(f"example {FAKE_AWS}  # scan-secrets: allow\n", encoding="utf-8")
        (self.dir / "clean.py").write_text("x = 1\n", encoding="utf-8")
        self.assertEqual(mod.scan_paths([str(self.dir)]), [])
        code, _ = self.run_main(self.dir)
        self.assertEqual(code, 0)

    def test_fingerprint_is_redacted(self):
        fp = mod.fingerprint(FAKE_GH)
        self.assertTrue(fp.startswith(FAKE_GH[:4]))
        self.assertIn(f"len={len(FAKE_GH)}", fp)
        self.assertNotIn(FAKE_GH[4:], fp)
        self.assertEqual(mod.fingerprint("abc"), "...(len=3)")

    def test_usage_and_missing_path(self):
        self.assertEqual(self.run_main()[0], 2)
        self.assertEqual(self.run_main(os.path.join(self.tmp.name, "nope"))[0], 2)


if __name__ == "__main__":
    unittest.main()
