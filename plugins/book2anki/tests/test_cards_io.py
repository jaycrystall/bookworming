"""Loading card modules must not require a deck writer.

verify runs before build and its tests must run on a machine that has never
installed genanki, so the loader lives apart from build_apkg.
"""
import os, subprocess, sys, tempfile, textwrap, unittest

from _util import SCRIPTS, load

ci = load("cards_io")


def write_module(root, rel, body):
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as fh:
        fh.write(textwrap.dedent(body))
    return p


class TestLoadCards(unittest.TestCase):
    def test_finds_modules_at_any_depth(self):
        with tempfile.TemporaryDirectory() as d:
            write_module(d, "ch03/slice-01.py", '''
                CARDS = [dict(Word="fret", Definition_EN="x")]
            ''')
            got = ci.load_cards(d)
            self.assertEqual([c["Word"] for c in got], ["fret"])
            self.assertEqual(got[0]["_src"], os.path.join("ch03", "slice-01.py"))

    def test_skips_underscore_modules(self):
        with tempfile.TemporaryDirectory() as d:
            write_module(d, "_scratch.py", 'CARDS = [dict(Word="fret")]\n')
            self.assertEqual(ci.load_cards(d), [])

    def test_joins_list_fields(self):
        with tempfile.TemporaryDirectory() as d:
            write_module(d, "a.py", 'CARDS = [dict(Word="fret", Examples=["a", "b"])]\n')
            self.assertEqual(ci.load_cards(d)[0]["Examples"], "a\nb")

    def test_duplicate_word_keeps_the_first(self):
        with tempfile.TemporaryDirectory() as d:
            write_module(d, "a.py", 'CARDS = [dict(Word="fret", Definition_EN="first")]\n')
            write_module(d, "b.py", 'CARDS = [dict(Word="Fret", Definition_EN="second")]\n')
            got = ci.load_cards(d)
            self.assertEqual(len(got), 1)
            self.assertEqual(got[0]["Definition_EN"], "first")

    def test_harvests_cards_even_if_module_exits(self):
        """A module that defines CARDS and then calls sys.exit() should still have its cards harvested."""
        with tempfile.TemporaryDirectory() as d:
            write_module(d, "a.py", '''
                CARDS = [dict(Word="defined", Definition_EN="before exit")]
                import sys; sys.exit(0)
            ''')
            write_module(d, "b.py", 'CARDS = [dict(Word="normal", Definition_EN="sibling")]\n')
            got = ci.load_cards(d)
            words = sorted([c["Word"] for c in got])
            self.assertEqual(words, ["defined", "normal"])
            self.assertEqual(len(got), 2)


class TestStdlibOnly(unittest.TestCase):
    def test_importing_it_does_not_pull_in_genanki(self):
        code = f"""import importlib.util, sys
sp = importlib.util.spec_from_file_location('cards_io', {os.path.join(SCRIPTS, 'cards_io.py')!r})
m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
assert 'genanki' not in sys.modules, 'cards_io dragged in genanki'
assert 'spacy' not in sys.modules, 'cards_io dragged in spacy'
"""
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
