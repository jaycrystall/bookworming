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


# ARPABET -> IPA. Stress is carried over as a leading mark, not per-phoneme.
ARPA = {
    "AA": "ɑ", "AE": "æ", "AH": "ʌ", "AO": "ɔ", "AW": "aʊ", "AY": "aɪ",
    "B": "b", "CH": "tʃ", "D": "d", "DH": "ð", "EH": "e", "ER": "ɜr",
    "EY": "eɪ", "F": "f", "G": "ɡ", "HH": "h", "IH": "ɪ", "IY": "iː",
    "JH": "dʒ", "K": "k", "L": "l", "M": "m", "N": "n", "NG": "ŋ",
    "OW": "əʊ", "OY": "ɔɪ", "P": "p", "R": "r", "S": "s", "SH": "ʃ",
    "T": "t", "TH": "θ", "UH": "ʊ", "UW": "uː", "V": "v", "W": "w",
    "Y": "j", "Z": "z", "ZH": "ʒ",
}
# Unstressed vowels reduce; getting this wrong is what makes a transcription
# look invented.
REDUCED = {"AH0": "ə", "ER0": "ər", "IH0": "ɪ", "AA0": "ə", "AE0": "ə",
           "EH0": "ə", "OW0": "ə", "UH0": "ə", "AO0": "ə"}
VOWELS = set("ɑæʌɔaeɜiɪʊuəoɒ")

_dict = None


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
            syms.append(REDUCED[ph]); continue
        stress = ph[-1] if ph[-1].isdigit() else ""
        sym = ARPA.get(ph[:-1] if stress else ph)
        if sym is None:
            continue
        if stress == "1" and stressed is None:
            stressed = len(syms)
        syms.append(sym)
    if not syms:
        return ""
    # The stress mark belongs before the whole syllable, so walk back from the
    # stressed vowel over its onset consonants. And a word with one vowel does
    # not need a mark at all.
    n_vowels = sum(1 for s in syms if s and s[0] in VOWELS)
    if stressed is not None and n_vowels > 1:
        i = stressed
        while i > 0 and syms[i - 1] and syms[i - 1][0] not in VOWELS:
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
