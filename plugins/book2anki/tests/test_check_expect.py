"""Golden-file comparison for chapter detection.

The corpus stays on the maintainer's disk; only the numbers it produced are
committed, so any change to score_split has to announce itself.
"""
import os, tempfile, unittest

from _util import load

check = load("check")


class Fake:
    def __init__(self, method, words):
        self.method = method
        self.units = [type("U", (), {"words": n, "label": "x"})() for n in words]
        self.matter = []


class TestCompare(unittest.TestCase):
    def test_agreement_is_silent(self):
        obs = {"method": "headings-h2", "units": 39, "median": 2100}
        self.assertEqual(check.compare("Book", obs, dict(obs)), [])

    def test_method_change_is_drift(self):
        obs = {"method": "spine", "units": 39, "median": 2100}
        exp = {"method": "headings-h2", "units": 39, "median": 2100}
        self.assertEqual(len(check.compare("Book", obs, exp)), 1)
        self.assertIn("headings-h2", check.compare("Book", obs, exp)[0])

    def test_unit_count_change_is_drift(self):
        obs = {"method": "toc", "units": 13, "median": 1855}
        exp = {"method": "toc", "units": 115, "median": 232}
        self.assertEqual(len(check.compare("Book", obs, exp)), 2)

    def test_median_tolerates_two_percent(self):
        exp = {"method": "toc", "units": 13, "median": 1000}
        self.assertEqual(check.compare("B", {**exp, "median": 1015}, exp), [])
        self.assertEqual(len(check.compare("B", {**exp, "median": 1300}, exp)), 1)


class TestRoundTrip(unittest.TestCase):
    def test_observed_then_loaded_matches(self):
        obs = check.observed(Fake("toc", [100, 200, 300]))
        self.assertEqual(obs["method"], "toc")
        self.assertEqual(obs["units"], 3)
        self.assertEqual(obs["median"], 200)

    def test_load_expected_skips_comments_and_blanks(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "expected.tsv")
            with open(p, "w", encoding="utf-8") as fh:
                fh.write("# key\ttitle\tmethod\tunits\tmedian\n\n"
                         "abc123def456\tWitcher\tspine\t139\t4100\n")
            exp = check.load_expected(p)
            self.assertEqual(list(exp), ["abc123def456"])
            self.assertEqual(exp["abc123def456"]["title"], "Witcher")
            self.assertEqual(exp["abc123def456"]["units"], 139)

    def test_load_expected_malformed_row_raises(self):
        # A row missing a column (four fields instead of five) must raise,
        # not silently unpack into a short tuple and corrupt the golden file.
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "expected.tsv")
            with open(p, "w", encoding="utf-8") as fh:
                fh.write("abc123def456\tspine\t139\t4100\n")
            with self.assertRaises(ValueError):
                check.load_expected(p)


class TestContentKey(unittest.TestCase):
    def test_stable_for_same_bytes(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "a.bin")
            with open(p, "wb") as fh:
                fh.write(b"same content" * 1000)
            self.assertEqual(check.content_key(p), check.content_key(p))

    def test_differs_for_different_bytes(self):
        with tempfile.TemporaryDirectory() as d:
            p1 = os.path.join(d, "a.bin")
            p2 = os.path.join(d, "b.bin")
            with open(p1, "wb") as fh:
                fh.write(b"hello world")
            with open(p2, "wb") as fh:
                fh.write(b"goodbye world")
            self.assertNotEqual(check.content_key(p1), check.content_key(p2))
