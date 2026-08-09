#!/usr/bin/env python3
"""
add_stats.py — where a word first appears and how often it comes back.

Units come from book_source.py and carry their own ordinal index, so nothing
here parses a number out of a heading. A book whose chapters are called
"The Gift of the Magi" works exactly like one that counts from 1.

Library. Stdlib only.
"""
# Drop this dir from sys.path so it can't shadow stdlib. See build_deck.py.
import os as _os, sys as _sys
_HERE = _os.path.realpath(_os.path.dirname(__file__))
_sys.path[:] = [p for p in _sys.path
                if _os.path.realpath(p or _os.getcwd()) != _HERE]
del _os, _sys, _HERE

import importlib.util, os, re, sys

_HERE = os.path.dirname(os.path.abspath(__file__))


def _load(name):
    sp = importlib.util.spec_from_file_location(name, os.path.join(_HERE, name + ".py"))
    m = importlib.util.module_from_spec(sp)
    sys.modules.setdefault(name, m)
    sp.loader.exec_module(m)
    return m


fq = _load("fill_quotes")


def scan(units, word):
    """-> (total occurrences, [unit indices where it occurs])"""
    pats = [re.compile(r"\b" + re.escape(f) + r"\b", re.I) for f in fq.forms(word)]
    total, hits = 0, []
    for u in units:
        n = sum(len(rx.findall(u.text)) for rx in pats)
        if n:
            total += n
            hits.append(u.index)
    return total, hits


def first_label(units, index, unit_word="ch."):
    """
    Human-readable position. Uses the book's own heading when it has one, and
    falls back to a numbered position when the structure is unlabelled.
    """
    by_index = {u.index: u for u in units}
    u = by_index.get(index)
    total = len(units)
    if u is None:
        return ""
    label = (u.label or "").strip()
    if not label or label.lower().startswith(("section ", "whole book")):
        return f"{unit_word} {index} of {total}"
    # a label that already carries its own number does not need a second one
    if re.search(r"\d", label):
        return f"{label} of {total}"
    return f"{label} ({index} of {total})"


def display_number(units, index):
    """
    What to call a unit in a compact list. When the book numbers its own
    chapters we echo that number, so FIRST APPEARANCE and FREQUENCY agree even
    though the unit index also counts a preface. Otherwise the index is used.
    """
    by_index = {u.index: u for u in units}
    u = by_index.get(index)
    if u:
        m = re.search(r"(\d{1,3})", u.label or "")
        if m:
            return m.group(1)
    return str(index)


def fmt_freq(total, hits, units=(), max_units=8, unit_word="ch."):
    if not total:
        return ""
    shown = hits[:max_units]
    tail = f" +{len(hits) - len(shown)} more" if len(hits) > len(shown) else ""
    nums = [display_number(units, h) for h in shown] if units else [str(h) for h in shown]
    return f"{total}\u00d7 in the book \u2014 {unit_word} " + ", ".join(nums) + tail


if __name__ == "__main__":
    book = fq.load_book(sys.argv[1])
    for w in sys.argv[2:]:
        n, hits = scan(book.units, w)
        print(f"{w}: {first_label(book.units, hits[0]) if hits else '-'} | "
              f"{fmt_freq(n, hits, book.units)}")
