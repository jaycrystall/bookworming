"""The shipped defaults and the documentation must agree.

This file exists because they did not: the docs promised a 100-word vetting
batch, with a reason attached, next to a template that shipped 300.
"""
import re, tomllib, unittest

from _util import PLUGIN, read
import os


class TestBatchSize(unittest.TestCase):
    def test_template_default_is_one_sitting(self):
        with open(os.path.join(PLUGIN, "templates", "book.toml"), "rb") as fh:
            cfg = tomllib.load(fh)
        self.assertEqual(cfg["select"]["batch"], 100)

    def test_docs_quote_the_shipped_default(self):
        for rel in (("README.md",), ("skills", "book2anki", "SKILL.md")):
            text = read(*rel)
            self.assertNotIn("batch of 300", text, f"{rel}: stale batch size")
            self.assertNotRegex(
                text, r"batch\s*=\s*300", f"{rel}: mirrors a default that no longer ships")


class TestLanguagePair(unittest.TestCase):
    """The pair is welded into the fields and the script check. Anyone deciding
    whether to install must be able to see that before they install."""

    USER_FACING = [("README.md",),
                   ("skills", "book2anki", "SKILL.md")]

    def test_plugin_docs_name_the_pair(self):
        for rel in self.USER_FACING:
            head = read(*rel)[:1200]
            self.assertIn("Russian", head,
                          f"{rel}: first screen never says the deck is English to Russian")

    def test_manifests_name_the_pair(self):
        import json
        root = os.path.dirname(os.path.dirname(PLUGIN))
        with open(os.path.join(root, ".claude-plugin", "marketplace.json"), encoding="utf-8") as fh:
            market = json.load(fh)
        entry = next(p for p in market["plugins"] if p["name"] == "book2anki")
        self.assertIn("Russian", entry["description"])
        with open(os.path.join(PLUGIN, ".claude-plugin", "plugin.json"), encoding="utf-8") as fh:
            self.assertIn("Russian", json.load(fh)["description"])
