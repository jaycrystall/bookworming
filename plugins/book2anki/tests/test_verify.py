"""Card identity, the verdict store, and what blocks a build."""
import os, tempfile, unittest

from _util import load

verify = load("verify")


def card(**over):
    c = {"Word": "fret", "POS_IPA": "verb · /fret/", "Level": "C1",
         "Definition_EN": "To worry continuously about small things.",
         "Translation_RU": "беспокоиться по мелочам",
         "Examples": "a\nb\nc", "Register": "Mixed — the intransitive is safe.",
         "Tags": "pos::verb"}
    c.update(over)
    return c


class TestCardHash(unittest.TestCase):
    def test_stable_across_calls(self):
        self.assertEqual(verify.card_hash(card()), verify.card_hash(card()))

    def test_changes_when_the_writer_changes_something(self):
        self.assertNotEqual(verify.card_hash(card()),
                            verify.card_hash(card(Definition_EN="Something else.")))

    def test_ignores_fields_computed_at_build(self):
        base = verify.card_hash(card())
        for f in verify.COMPUTED:
            self.assertEqual(base, verify.card_hash(card(**{f: "anything"})),
                             f"{f} is computed at build and must not change identity")

    def test_ignores_the_source_path(self):
        self.assertEqual(verify.card_hash(card()), verify.card_hash(card(_src="ch03/s1.py")))

    def test_absent_optional_field_hashes_like_an_empty_one(self):
        """Collocations="" and no Collocations key at all mean the same thing
        and render identically, so they must not get different verdicts."""
        with_empty = card(Collocations="")
        without = card()
        self.assertNotIn("Collocations", without)
        self.assertEqual(verify.card_hash(with_empty), verify.card_hash(without))


class TestStore(unittest.TestCase):
    def test_round_trip(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "slice-01.verdicts.json")
            h = verify.card_hash(card())
            verify.save_store(p, {h: {"word": "fret", "findings": [], "override": None}})
            self.assertEqual(verify.load_store(p)[h]["word"], "fret")

    def test_missing_file_is_an_empty_store(self):
        self.assertEqual(verify.load_store("/nonexistent/slice-99.verdicts.json"), {})


class TestBlocking(unittest.TestCase):
    def setUp(self):
        self.c = card()
        self.h = verify.card_hash(self.c)

    def test_unverified_card_does_not_block(self):
        self.assertEqual(verify.blocking({}, self.c), [])

    def test_clean_verdict_does_not_block(self):
        store = {self.h: {"word": "fret", "findings": [], "override": None}}
        self.assertEqual(verify.blocking(store, self.c), [])

    def test_factual_finding_blocks(self):
        store = {self.h: {"word": "fret", "override": None,
                          "findings": [{"severity": "factual", "claim": "not dated"}]}}
        self.assertEqual(len(verify.blocking(store, self.c)), 1)

    def test_softer_findings_do_not_block(self):
        for sev in ("questionable", "stylistic"):
            store = {self.h: {"word": "fret", "override": None,
                              "findings": [{"severity": sev, "claim": "hmm"}]}}
            self.assertEqual(verify.blocking(store, self.c), [], sev)

    def test_override_clears_a_factual_finding(self):
        store = {self.h: {"word": "fret", "override": {"reason": "book uses this sense"},
                          "findings": [{"severity": "factual", "claim": "not dated"}]}}
        self.assertEqual(verify.blocking(store, self.c), [])

    def test_override_dies_when_the_card_changes(self):
        store = {self.h: {"word": "fret", "override": {"reason": "checked"},
                          "findings": [{"severity": "factual", "claim": "not dated"}]}}
        edited = card(Definition_EN="A different definition entirely.")
        self.assertEqual(verify.blocking(store, edited), [],
                         "an edited card is unverified, not overridden")
        self.assertNotIn(verify.card_hash(edited), store)
