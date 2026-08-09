#!/usr/bin/env python3
"""
fill_quotes.py — choose sentences from the book to illustrate a word.

Chapter structure comes from book_source.py, which discovers it rather than
assuming the book says "Chapter". Nothing in here depends on a heading holding
a number, or on the book having a table of contents at all.

Library; run it directly only to spot-check a book:

    python3 fill_quotes.py book.epub fret "stir up"

Stdlib only.
"""
# Drop this dir from sys.path so it can't shadow stdlib. See build_deck.py.
import os as _os, sys as _sys
_HERE = _os.path.realpath(_os.path.dirname(__file__))
_sys.path[:] = [p for p in _sys.path
                if _os.path.realpath(p or _os.getcwd()) != _HERE]
del _os, _sys, _HERE

import importlib.util, os, re, sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_sp = importlib.util.spec_from_file_location(
    "book_source", os.path.join(_HERE, "book_source.py"))
book_source = importlib.util.module_from_spec(_sp)
sys.modules.setdefault("book_source", book_source)
_sp.loader.exec_module(book_source)

load_book = book_source.load

# ------------------------------------------------------------ inflected forms
VOWELS = "aeiou"


def forms(word, pos_hint=""):
    """Surface forms of a headword, including doubled consonants and particles."""
    w = word.strip().lower()
    if " " in w:                                    # phrasal verb: verb + particle
        v, rest = w.split(" ", 1)
        return [f"{f} {rest}" for f in forms(v, "verb")]
    out = {w}
    out |= {w + "s", w + "es", w + "ed", w + "ing", w + "ly"}
    if w.endswith("e"):
        out |= {w[:-1] + "ing", w + "d", w[:-1] + "ed"}
    if w.endswith("y") and len(w) > 2 and w[-2] not in VOWELS:
        out |= {w[:-1] + "ies", w[:-1] + "ied", w[:-1] + "ier", w[:-1] + "iest"}
    if (len(w) > 2 and w[-1] not in VOWELS + "wxy"
            and w[-2] in VOWELS and w[-3] not in VOWELS):
        out |= {w + w[-1] + "ed", w + w[-1] + "ing", w + w[-1] + "er"}
    if w.endswith(("s", "x", "z", "ch", "sh")):
        out.add(w + "es")
    return sorted(out, key=len, reverse=True)


SENT_SPLIT = re.compile(r'(?<=[.!?])["\u201d\u2019\')]*\s+(?=["\u201c\u2018(]*[A-Z\u0410-\u042f])')


def sentences(text):
    text = re.sub(r"\s+", " ", text)
    for s in SENT_SPLIT.split(text):
        s = s.strip()
        if 15 <= len(s) <= 400:
            yield s


# ------------------------------------------------------------ quote selection
def pick(units, word, hints=(), lo=9, hi=26, want=1):
    """
    Up to `want` marked-up sentences, taken from different units where the book
    allows it.

    `hints` is an optional set of unit indices to prefer. It only breaks ties:
    sentence length outranks it, because a forty-word quote makes a poor card
    whichever chapter it came from.
    """
    pats = [re.compile(r"\b" + re.escape(f) + r"\b", re.I) for f in forms(word)]
    hints = {int(h) for h in hints if str(h).isdigit()}
    found = []                                   # (score, unit index, sentence)
    for u in units:
        bonus = 0 if u.index in hints else 1
        for sent in sentences(u.text):
            for rx in pats:
                m = rx.search(sent)
                if not m:
                    continue
                n = len(sent.split())
                a, b = m.span()
                fit = 0 if lo <= n <= hi else (2 if n > hi + 8 else 1)
                found.append(((fit, bonus, abs(n - 16)), u.index,
                              sent[:a] + "<b>" + sent[a:b] + "</b>" + sent[b:]))
                break
    found.sort(key=lambda x: x[0])

    out, used = [], set()
    for _, idx, sent in found:                   # first pass: one per unit
        if idx in used:
            continue
        used.add(idx)
        out.append(sent)
        if len(out) == want:
            return out
    for _, _, sent in found:                     # top up if the word is rare
        if sent not in out:
            out.append(sent)
            if len(out) == want:
                break
    return out


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("usage: fill_quotes.py <book.epub> [word ...]")
    book = load_book(sys.argv[1])
    print(book.summary)
    for w in sys.argv[2:]:
        for q in pick(book.units, w, want=2):
            print(f"  {w}: {re.sub('<[^>]+>', '', q)}")
