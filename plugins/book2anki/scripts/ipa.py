#!/usr/bin/env python3
"""
ipa.py — pronunciation for a headword, looked up rather than generated.

IPA is a dictionary fact. A model asked for it produces something plausible and
occasionally wrong, at a cost of a few tokens per card; a table produces the
right answer for free. This module maps CMUdict's ARPABET to IPA and is used by
analyse.py so the transcription lands in profile.json once per word.

Needs `cmudict` (analyse-time only, like spaCy). Returns "" when the word is
absent, and the card simply shows the part of speech alone.
"""
# Drop this dir from sys.path so it can't shadow stdlib. See build_deck.py.
import os as _os, sys as _sys
_HERE = _os.path.realpath(_os.path.dirname(__file__))
_sys.path[:] = [p for p in _sys.path
                if _os.path.realpath(p or _os.getcwd()) != _HERE]
del _os, _sys, _HERE


# ARPABET -> IPA, General American throughout. CMUdict is an American
# dictionary, so a British target would need the vowels re-derived rather than
# re-spelled; mixing the two — `OW -> əʊ` beside `ER -> ɜr` — is what put an /r/
# in `exploration` that neither accent has.
ARPA = {
    "AA": "ɑ", "AE": "æ", "AH": "ʌ", "AO": "ɔ", "AW": "aʊ", "AY": "aɪ",
    "B": "b", "CH": "tʃ", "D": "d", "DH": "ð", "EH": "ɛ", "ER": "ɜr",
    "EY": "eɪ", "F": "f", "G": "ɡ", "HH": "h", "IH": "ɪ", "IY": "i",
    "JH": "dʒ", "K": "k", "L": "l", "M": "m", "N": "n", "NG": "ŋ",
    "OW": "oʊ", "OY": "ɔɪ", "P": "p", "R": "r", "S": "s", "SH": "ʃ",
    "T": "t", "TH": "θ", "UH": "ʊ", "UW": "u", "V": "v", "W": "w",
    "Y": "j", "Z": "z", "ZH": "ʒ",
}
# CMUdict's trailing 0 means "carries no stress", not "is reduced". Only AH0 is
# its schwa; AA0, AE0, EH0, AO0, OW0 and UH0 keep their quality and mapping them
# all to ə is what turned `audacity` (AA0 D AE1 ...) into /əˈdæsəti/. IH0 and
# ER0 stay because CMUdict does use them for the reduced /ɪ/ and /ər/.
REDUCED = {"AH0": "ə", "ER0": "ər", "IH0": "ɪ"}
# An r-coloured vowel is stored as one ARPABET phoneme but behaves as two
# segments: in `exploration` the /r/ is the onset of the stressed syllable, and
# it can only be pulled across the stress mark if it is a symbol of its own.
SPLIT_R = {"ɜr": ["ɜ", "r"], "ər": ["ə", "r"]}
VOWELS = set("ɑæʌɔaeɛɜiɪʊuəoɒ")

_dict = None


# Consonant clusters English allows at the start of a syllable. Anything not
# here belongs to the coda of the syllable before, which is the only thing the
# stress mark has to get right. A single consonant is always a legal onset and
# is not listed.
_ONSET2 = {
    "pl", "bl", "kl", "gl", "fl", "sl", "ʃl",    # stop/fricative + l — no *tl, *dl
    "pr", "br", "tr", "dr", "kr", "gr", "fr", "θr", "ʃr",
    "tw", "dw", "kw", "gw", "θw", "sw", "hw",
    "sp", "st", "sk", "sm", "sn", "sf", "sv",
    "pj", "bj", "tj", "dj", "kj", "gj", "fj", "vj", "hj", "mj", "nj", "lj",
}
_ONSET3 = {"s" + c + l for c in "ptk" for l in "lrjw"} - {"stl", "skl"}
ONSETS = _ONSET2 | _ONSET3


def _load():
    global _dict
    if _dict is None:
        try:
            import cmudict
            _dict = cmudict.dict()
        except Exception:
            _dict = {}
    return _dict


def _one(word):
    entries = _load().get(word)
    if not entries:
        return ""
    syms, stressed = [], None
    for ph in entries[0]:
        if ph in REDUCED:
            syms.extend(SPLIT_R.get(REDUCED[ph], [REDUCED[ph]])); continue
        stress = ph[-1] if ph[-1].isdigit() else ""
        sym = ARPA.get(ph[:-1] if stress else ph)
        if sym is None:
            continue
        if stress == "1" and stressed is None:
            stressed = len(syms)
        syms.extend(SPLIT_R.get(sym, [sym]))
    if not syms:
        return ""
    # The stress mark belongs before the whole syllable, so walk back from the
    # stressed vowel over its onset consonants. And a word with one vowel does
    # not need a mark at all.
    #
    # Walking back over *every* consonant is what produced /wɪˈðdrɔəl/ and
    # /vɑləˈntɪr/: English has no /ðdr/ or /nt/ onset, and a reader trusting the
    # transcription would syllabify the word wrongly. Only clusters English
    # actually permits word-initially may be pulled across; the rest stay with
    # the preceding syllable, which is what a coda is.
    n_vowels = sum(1 for s in syms if s and s[0] in VOWELS)
    if stressed is not None and n_vowels > 1:
        i = stressed
        while i > 0 and syms[i - 1] and syms[i - 1][0] not in VOWELS:
            cluster = "".join(syms[i - 1:stressed])
            if len(cluster) > 1 and cluster not in ONSETS:
                break                            # a single consonant always may
            i -= 1
        syms.insert(i, "ˈ")
    return "".join(syms)


def transcribe(word):
    """-> '/ˈtʃerɪʃ/' or '' when the word is not in the dictionary."""
    w = (word or "").strip().lower()
    if not w:
        return ""
    parts = [_one(p) for p in w.split()]
    if not parts[0]:
        return ""
    return "/" + " ".join(p for p in parts if p) + "/"


POS_WORD = {"NOUN": "noun", "VERB": "verb", "ADJ": "adjective", "ADV": "adverb",
            "PHRASAL": "phrasal verb"}


def pos_ipa(word, pos):
    """The card's POS_IPA field, assembled rather than authored."""
    head = POS_WORD.get(pos, (pos or "").lower())
    t = transcribe(word)
    return f"{head} · {t}" if t else head


if __name__ == "__main__":
    import sys
    for w in sys.argv[1:]:
        print(f"{w:<16}{transcribe(w)}")
