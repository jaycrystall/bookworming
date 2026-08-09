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
