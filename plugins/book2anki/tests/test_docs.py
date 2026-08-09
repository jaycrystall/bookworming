"""The shipped defaults and the documentation must agree.

This file exists because they did not: the docs promised a 100-word vetting
batch, with a reason attached, next to a template that shipped 300.
"""
import os, tomllib, unittest

from _util import PLUGIN, read, read_root, load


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

    def test_plugin_readme_opening_names_the_pair(self):
        """The plugin README's opening paragraph must state the language pair."""
        opening = read("README.md").split("---")[0]
        self.assertIn("Russian", opening,
                      "README.md: opening paragraph must name the English-Russian pair")

    def test_root_readme_names_the_pair(self):
        """The root README is the marketplace's shop window — for most readers
        it is the first and only page they see, and `read` resolves against the
        plugin, so this one needs `read_root` and went uncovered without it."""
        self.assertIn("Russian", read_root("README.md"),
                      "root README.md must name the English-Russian pair")

    def test_skill_frontmatter_names_the_pair(self):
        """The SKILL.md frontmatter description is what Claude Code surfaces when
        listing skills; it must state the language pair."""
        text = read("skills", "book2anki", "SKILL.md")
        # Parse frontmatter (content between first and second ---)
        parts = text.split("---")
        self.assertGreaterEqual(len(parts), 3, "SKILL.md must have YAML frontmatter")
        frontmatter = parts[1]
        self.assertIn("Russian", frontmatter,
                      "SKILL.md: frontmatter must name the English-Russian pair")

    def test_manifests_name_the_pair(self):
        import json
        root = os.path.dirname(os.path.dirname(PLUGIN))
        with open(os.path.join(root, ".claude-plugin", "marketplace.json"), encoding="utf-8") as fh:
            market = json.load(fh)
        entry = next(p for p in market["plugins"] if p["name"] == "book2anki")
        self.assertIn("Russian", entry["description"],
                      "marketplace.json: description must name the English-Russian pair")
        with open(os.path.join(PLUGIN, ".claude-plugin", "plugin.json"), encoding="utf-8") as fh:
            plugin_desc = json.load(fh)["description"]
            self.assertIn("Russian", plugin_desc,
                          "plugin.json: description must name the English-Russian pair")


class TestManifestVersions(unittest.TestCase):
    """`version` is declared twice and Claude Code reads plugin.json first, so a
    marketplace entry left behind hands every user a cached copy of the old
    plugin while the repository says it shipped a new one."""

    def test_the_two_declared_versions_agree(self):
        import json
        with open(os.path.join(PLUGIN, ".claude-plugin", "plugin.json"),
                  encoding="utf-8") as fh:
            plugin = json.load(fh)["version"]
        market = json.loads(read_root(".claude-plugin", "marketplace.json"))
        entry = next(p for p in market["plugins"] if p["name"] == "book2anki")
        self.assertEqual(plugin, entry["version"],
                         "plugin.json and the marketplace entry declare different "
                         "versions — bump both or neither")


class TestDefaultsTemplateAlignment(unittest.TestCase):
    """DEFAULTS and templates/book.toml must not drift on keys they both define.

    Template values are documented with rationale; DEFAULTS are code. When both
    define the same key, the value must match to prevent silent misconfiguration.
    """

    def test_defaults_and_template_agree(self):
        """For each section in both DEFAULTS and template, shared keys must have equal values."""
        an = load("analyse")
        defaults = an.DEFAULTS

        with open(os.path.join(PLUGIN, "templates", "book.toml"), "rb") as fh:
            template = tomllib.load(fh)

        mismatches = []
        for section in defaults:
            if not isinstance(defaults[section], dict) or section not in template:
                continue
            if not isinstance(template[section], dict):
                continue

            for key in defaults[section]:
                if key in template[section]:
                    if defaults[section][key] != template[section][key]:
                        mismatches.append(
                            f"[{section}] {key}: DEFAULTS={defaults[section][key]!r} "
                            f"but templates/book.toml={template[section][key]!r}"
                        )

        self.assertEqual([], mismatches,
                         "DEFAULTS and templates/book.toml values disagree:\n" +
                         "\n".join(mismatches))
