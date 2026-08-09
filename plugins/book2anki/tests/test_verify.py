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

    def test_a_damaged_store_is_not_an_empty_one(self):
        """The dangerous repair of this code is to catch the parse error and
        return {}. blocking() would then find nothing, and a card a checker
        called false would ship as though it had passed. Damage must raise."""
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "slice-01.verdicts.json")
            with open(p, "w", encoding="utf-8") as fh:
                fh.write('{"abc": {"word": "fret", "findings": [')
            with self.assertRaises(ValueError) as caught:
                verify.load_store(p)
            self.assertIn(p, str(caught.exception),
                          "the message must name the file, or it cannot be repaired")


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


class TestRenderCard(unittest.TestCase):
    def test_shows_the_card(self):
        out = verify.render_card(card())
        self.assertIn("fret", out)
        self.assertIn("беспокоиться по мелочам", out)

    def test_withholds_everything_the_checker_must_not_see(self):
        c = card(Book_Sentence="I've been fretting about it.",
                 Stat_First="Chapter 12 of 39", _src="ch12/slice-01.py")
        out = verify.render_card(c)
        self.assertNotIn("fretting about it", out, "the book quote leaked into a cold read")
        self.assertNotIn("Chapter 12", out)
        self.assertNotIn("slice-01", out)


class TestParseVerdicts(unittest.TestCase):
    def test_clean_card(self):
        self.assertEqual(verify.parse_verdicts("= fret\nok\n"), {"fret": []})

    def test_one_finding(self):
        got = verify.parse_verdicts(
            "= fret\nfactual  The register block dates the transitive use to 1900.\n")
        self.assertEqual(got["fret"][0]["severity"], "factual")
        self.assertIn("1900", got["fret"][0]["claim"])

    def test_several_cards_and_severities(self):
        got = verify.parse_verdicts(
            "= fret\nok\n\n= notion\nquestionable  The synonym list is thin.\n"
            "stylistic  Definition runs long.\n")
        self.assertEqual(got["fret"], [])
        self.assertEqual(len(got["notion"]), 2)

    def test_unknown_severity_is_an_error(self):
        with self.assertRaises(ValueError):
            verify.parse_verdicts("= fret\nwrong  no such severity\n")

    def test_finding_without_a_claim_is_an_error(self):
        with self.assertRaises(ValueError):
            verify.parse_verdicts("= fret\nfactual\n")

    def test_findings_before_any_headword_are_an_error(self):
        with self.assertRaises(ValueError):
            verify.parse_verdicts("factual  orphaned\n")


class TestPending(unittest.TestCase):
    def test_lists_only_unverified_versions(self):
        with tempfile.TemporaryDirectory() as d:
            c = card(); c["_src"] = "ch03/slice-01.py"
            self.assertEqual(len(verify.pending([c], d)), 1)
            p = verify.store_path(d, "ch03/slice-01")
            verify.save_store(p, {verify.card_hash(c): {"word": "fret", "findings": [],
                                                        "override": None}})
            self.assertEqual(verify.pending([c], d), [])
            c["Definition_EN"] = "Edited."
            self.assertEqual(len(verify.pending([c], d)), 1)


class TestApplyVerdicts(unittest.TestCase):
    """--accept must bind a verdict to the exact text that was emitted, not to
    whatever the card looks like when --accept happens to run. See verify.py's
    module docstring: pending.keys.json is the identity carried from --emit."""

    def setUp(self):
        self.c = card(); self.c["_src"] = "ch03/slice-01.py"
        self.by_word = {"fret": self.c}

    def _emit_keys(self, d, card_obj):
        """Write the companion file the way `--emit` does.

        Goes through `verify.emit_keys` rather than building the mapping here:
        a hand-built one would keep these tests green if --emit changed how it
        keys a word, while real accepts silently skipped everything.
        """
        verify.save_keys(verify.keys_path(d), verify.emit_keys([card_obj]))

    def test_verdict_for_an_unchanged_card_is_stored(self):
        with tempfile.TemporaryDirectory() as d:
            self._emit_keys(d, self.c)
            verdicts = {"fret": [{"severity": "factual", "claim": "wrong"}]}
            touched, blocked, skipped = verify.apply_verdicts(verdicts, self.by_word, d)
            self.assertEqual(skipped, [])
            self.assertEqual(blocked, 1)
            store = verify.load_store(verify.store_path(d, "ch03/slice-01"))
            self.assertIn(verify.card_hash(self.c), store)
            self.assertEqual(store[verify.card_hash(self.c)]["findings"][0]["claim"],
                             "wrong")

    def test_verdict_for_a_card_edited_after_emit_is_skipped_and_store_untouched(self):
        with tempfile.TemporaryDirectory() as d:
            self._emit_keys(d, self.c)
            # The operator fixes the card between --emit and --accept.
            self.c["Definition_EN"] = "A corrected definition."
            verdicts = {"fret": [{"severity": "factual", "claim": "was wrong"}]}
            touched, blocked, skipped = verify.apply_verdicts(verdicts, self.by_word, d)
            self.assertEqual(len(skipped), 1)
            self.assertEqual(skipped[0][0], "fret")
            self.assertIn("changed after being sent", skipped[0][1])
            self.assertEqual(blocked, 0)
            store = verify.load_store(verify.store_path(d, "ch03/slice-01"))
            self.assertEqual(store, {}, "the edited card must not gain a verdict")

    def test_word_absent_from_the_companion_file_is_skipped(self):
        with tempfile.TemporaryDirectory() as d:
            # No --emit ever ran for this word — e.g. a hand-written verdicts file.
            verdicts = {"fret": [{"severity": "factual", "claim": "made up"}]}
            touched, blocked, skipped = verify.apply_verdicts(verdicts, self.by_word, d)
            self.assertEqual(len(skipped), 1)
            self.assertEqual(skipped[0][0], "fret")
            self.assertIn("no emit record", skipped[0][1])
            store = verify.load_store(verify.store_path(d, "ch03/slice-01"))
            self.assertEqual(store, {})


class TestEmitKeys(unittest.TestCase):
    """The half of the binding that --emit owns.

    TestApplyVerdicts covers what --accept does with the companion file. These
    cover that --emit writes the file --accept expects: without them the two
    halves could disagree and every test above would still pass.
    """

    def test_keys_are_spelled_the_way_a_verdict_header_parses(self):
        c = card(Word="  Fret  ")
        parsed = list(verify.parse_verdicts(f"= {c['Word']}\nok\n"))
        self.assertEqual(list(verify.emit_keys([c])), parsed,
                         "a word emitted one way and parsed another never matches")

    def test_the_value_is_the_cards_hash_at_emit_time(self):
        c = card()
        self.assertEqual(verify.emit_keys([c])["fret"], verify.card_hash(c))

    def test_an_untouched_emitted_card_survives_the_round_trip(self):
        with tempfile.TemporaryDirectory() as d:
            c = card(Word="Fret"); c["_src"] = "ch03/slice-01.py"
            verify.save_keys(verify.keys_path(d), verify.emit_keys([c]))
            verdicts = verify.parse_verdicts("= Fret\nok\n")
            _, _, skipped = verify.apply_verdicts(verdicts, {"fret": c}, d)
            self.assertEqual(skipped, [],
                             "emit then accept, with no edit between, must store")


class TestLoadKeys(unittest.TestCase):
    def test_a_missing_file_reads_as_no_record(self):
        self.assertIsNone(verify.load_keys("/nonexistent/verify/pending.keys.json"))

    def test_a_damaged_file_raises_rather_than_posing_as_no_record(self):
        """Damage must not be silently reported as "never emitted" — that reason
        would misdescribe what happened and send the reader to re-emit blind."""
        with tempfile.TemporaryDirectory() as d:
            p = verify.keys_path(d)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w", encoding="utf-8") as fh:
                fh.write('{"fret": "truncated')
            with self.assertRaises(ValueError) as caught:
                verify.load_keys(p)
            self.assertIn("--emit again", str(caught.exception))


# build_deck.py loads build_apkg.py, which does `import re, genanki` at module
# top with no guard (build_apkg.py:11), so an interpreter without genanki cannot
# import build_deck at all. Only TestGate needs build_deck; every other class in
# this file is stdlib-only and must keep running regardless. Match the discipline
# in test_no_stdlib_shadowing.py: skip only on an exact missing-optional-
# dependency name, and let any other ModuleNotFoundError (e.g. a typo inside
# build_deck's own imports) surface as a real error rather than a silent skip.
_OPTIONAL_DEPS = {"genanki", "spacy", "wordfreq", "cmudict"}
try:
    bd = load("build_deck")
    _BD_MISSING = None
except ModuleNotFoundError as e:
    if e.name not in _OPTIONAL_DEPS:
        raise
    bd = None
    _BD_MISSING = e.name


@unittest.skipIf(bd is None,
                 f"build_deck needs optional dependency {_BD_MISSING!r}, not installed here")
class TestGate(unittest.TestCase):
    def test_a_damaged_store_stops_the_gate_rather_than_passing_the_card(self):
        """A card carrying a factual finding must not ship because the file
        recording it became unreadable. The gate lets the error out; build_deck
        turns it into a message and refuses."""
        with tempfile.TemporaryDirectory() as d:
            c = card(); c["_src"] = "ch03/slice-01.py"
            p = verify.store_path(d, "ch03/slice-01")
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w", encoding="utf-8") as fh:
                fh.write("{ truncated")
            with self.assertRaises(ValueError):
                bd.gate([c], d)

    def test_clean_book_does_not_block(self):
        with tempfile.TemporaryDirectory() as d:
            c = card(); c["_src"] = "ch03/slice-01.py"
            verify.save_store(verify.store_path(d, "ch03/slice-01"),
                              {verify.card_hash(c): {"word": "fret", "findings": [],
                                                     "override": None}})
            self.assertEqual(bd.gate([c], d), [])

    def test_factual_finding_is_reported_with_its_claim(self):
        with tempfile.TemporaryDirectory() as d:
            c = card(); c["_src"] = "ch03/slice-01.py"
            verify.save_store(verify.store_path(d, "ch03/slice-01"),
                              {verify.card_hash(c): {
                                  "word": "fret", "override": None,
                                  "findings": [{"severity": "factual",
                                                "claim": "not dated since 1900"}]}})
            got = bd.gate([c], d)
            self.assertEqual(got, [("fret", "not dated since 1900")])

    def test_unverified_cards_do_not_block(self):
        with tempfile.TemporaryDirectory() as d:
            c = card(); c["_src"] = "ch03/slice-01.py"
            self.assertEqual(bd.gate([c], d), [])
