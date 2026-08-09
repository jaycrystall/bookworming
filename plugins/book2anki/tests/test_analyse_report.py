"""The profile must state the scale of the commitment in the unit the reader
pays it in — sittings — not only as a word count."""
import math, unittest

from _util import load

an = load("analyse")


class TestSittings(unittest.TestCase):
    def test_rounds_up(self):
        self.assertEqual(an.sittings(100, 100), 1)
        self.assertEqual(an.sittings(101, 100), 2)
        self.assertEqual(an.sittings(1400, 100), 14)

    def test_empty_pool_is_no_sittings(self):
        self.assertEqual(an.sittings(0, 100), 0)

    def test_batch_of_zero_does_not_divide_by_zero(self):
        self.assertEqual(an.sittings(500, 0), 0)
