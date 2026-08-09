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


class TestMatchExpected(unittest.TestCase):
    def test_unpinned_books_are_one_summary_not_one_per_book(self):
        # A curated golden file pins only a handful of books. A run over a
        # much larger shelf must summarise the rest as a single "unpinned"
        # count, not report each of them individually — that used to bury
        # the drift/no-drift verdict under one line per unpinned book.
        exp = {"k1": {"title": "Pinned Book", "method": "toc",
                      "units": 10, "median": 1000}}
        seen = {
            "k1": {"title": "Pinned Book", "method": "toc",
                   "units": 10, "median": 1000},
            "k2": {"title": "Unpinned A", "method": "spine",
                   "units": 5, "median": 500},
            "k3": {"title": "Unpinned B", "method": "spine",
                   "units": 6, "median": 600},
            "k4": {"title": "Unpinned C", "method": "spine",
                   "units": 7, "median": 700},
        }
        drifted, unpinned, missing = check.match_expected(seen, exp)
        self.assertEqual(drifted, [])
        self.assertEqual(missing, [])
        # One collection, not one print call per book: three unpinned books
        # collapse to a single list of length 3, ready for a single summary
        # line ("3 scanned book(s) are not pinned in ...").
        self.assertEqual(len(unpinned), 3)
        self.assertEqual(unpinned, ["Unpinned A", "Unpinned B", "Unpinned C"])

    def test_pinned_book_still_compared_for_drift(self):
        exp = {"k1": {"title": "Pinned Book", "method": "toc",
                      "units": 10, "median": 1000}}
        seen = {"k1": {"title": "Pinned Book", "method": "spine",
                       "units": 10, "median": 1000}}
        drifted, unpinned, missing = check.match_expected(seen, exp)
        self.assertEqual(unpinned, [])
        self.assertEqual(len(drifted), 1)
        self.assertEqual(drifted[0][0], "Pinned Book")

    def test_missing_book_reported_by_title(self):
        exp = {"k1": {"title": "Never Scanned", "method": "toc",
                      "units": 10, "median": 1000}}
        drifted, unpinned, missing = check.match_expected({}, exp)
        self.assertEqual(missing, ["Never Scanned"])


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
