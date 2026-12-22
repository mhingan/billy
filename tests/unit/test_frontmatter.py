import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "installer"))
from skillmeta import FrontmatterError, discover_skills, parse_frontmatter  # noqa: E402

GOOD = """---
name: demo-skill
description: Does a thing. Use when demoing.
license: MIT
metadata:
  title: Demo Skill
  version: "0.1.0"
  tags: a, b
---
# Body
"""


class FrontmatterTest(unittest.TestCase):
    def test_parses_subset(self):
        fm, body = parse_frontmatter(GOOD)
        self.assertEqual(fm["name"], "demo-skill")
        self.assertEqual(fm["metadata"], {"title": "Demo Skill", "version": "0.1.0", "tags": "a, b"})
        self.assertTrue(body.startswith("# Body"))

    def test_booleans(self):
        fm, _ = parse_frontmatter("---\nname: x\ndisable-model-invocation: true\n---\n")
        self.assertIs(fm["disable-model-invocation"], True)

    def test_rejects_ambiguous_and_unsupported(self):
        bad = [
            "name: x",                                        # no delimiter
            "---\nname: x\n",                                  # no closing
            "---\ndescription: a: b\n---\n",                   # colon-space in plain scalar
            "---\ntags:\n  - a\n---\n",                        # lists
            "---\nmetadata:\n  deep:\n    x: y\n---\n",        # nesting > 1
            "---\nname: x\nname: y\n---\n",                    # duplicate
            "---\n\tname: x\n---\n",                           # tab
            "---\ndescription: |\n  block\n---\n",             # block scalar
            "---\nname: 'it's'\n---\n",                        # bad quoting
        ]
        for text in bad:
            with self.assertRaises(FrontmatterError, msg=text):
                parse_frontmatter(text)

    def test_quoted_values(self):
        fm, _ = parse_frontmatter("---\na: \"x: y\"\nb: 'it''s'\n---\n")
        self.assertEqual(fm, {"a": "x: y", "b": "it's"})

    def test_agrees_with_pyyaml_when_available(self):
        try:
            import yaml
        except ImportError:
            self.skipTest("PyYAML not installed")
        for s in discover_skills(ROOT):
            text = (s.path / "SKILL.md").read_text(encoding="utf-8")
            block = text.split("---\n", 2)[1]
            self.assertEqual(yaml.safe_load(block), s.frontmatter, s.id)


if __name__ == "__main__":
    unittest.main()
