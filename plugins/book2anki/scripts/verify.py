#!/usr/bin/env python3
"""
verify.py — an independent reader checks the written cards before they ship.

    python3 verify.py --config book.toml --emit          work for the next agent
    python3 verify.py --config book.toml --accept F      read its verdicts back
    python3 verify.py --config book.toml --status
    python3 verify.py --config book.toml --override fret --reason "..."

The writer of a card is the worst judge of it, so the checker never sees the
writing prompt: it gets the headword and the finished card and nothing else — no
profile, no book quote, no writing standards. A checker holding the style guide
reports style, and style disagreements are cheap and numerous enough to bury the
few factual ones that justify the pass.

A verdict is keyed by a hash of the fields the *writer* produced. Quotes,
statistics and cloze fields are computed at build, so rebuilding never
invalidates a verdict; editing a definition always does. An override is stored
under the same hash, which gives it the property an override should have — it
expires the moment the card it excused is changed.

Stdlib only.
"""
# Drop this dir from sys.path so it can't shadow stdlib. See build_deck.py.
import os as _os, sys as _sys
_HERE = _os.path.dirname(_os.path.abspath(__file__))
_sys.path[:] = [p for p in _sys.path
                if _os.path.abspath(p or _os.getcwd()) != _HERE]
del _os, _sys, _HERE

import argparse, hashlib, importlib.util, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))


def _load(name):
    sp = importlib.util.spec_from_file_location(name, os.path.join(HERE, name + ".py"))
    m = importlib.util.module_from_spec(sp); sys.modules.setdefault(name, m)
    try: sp.loader.exec_module(m)
    except SystemExit: pass
    return m


# Everything build computes. These are exactly the fields cards_from_text.py
# refuses to let a writer set, which is why they cannot be part of identity.
COMPUTED = ("Book_Sentence", "Book_Sentence_2", "Stat_First", "Stat_Freq",
            "Register_Verdict", "Cloze_On", "Cloze_Front", "Cloze_Source")

SEVERITIES = ("factual", "questionable", "stylistic")
BLOCKS = ("factual",)


def card_hash(card):
    """Identity of a card as its writer left it.

    Fields whose stripped value is empty are skipped entirely, so a card
    carrying e.g. Collocations="" hashes the same as one where Collocations
    is absent altogether — both mean the same thing and render identically,
    and an edit that merely drops an empty field must not look like a change.
    """
    parts = []
    for field in sorted(k for k in card
                        if not k.startswith("_") and k not in COMPUTED):
        val = card[field]
        if isinstance(val, (list, tuple)):
            val = "\n".join(val)
        val = (val or "").strip()
        if not val:
            continue
        parts.append(f"{field}\x00{val}")
    return hashlib.sha256("\x01".join(parts).encode("utf-8")).hexdigest()[:16]


def store_path(book_dir, slice_name):
    """Beside the slice's quotes, so one slice's artefacts stay together."""
    return os.path.join(book_dir, "gen", slice_name + ".verdicts.json")


def load_store(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (FileNotFoundError, NotADirectoryError):
        return {}


def save_store(path, store):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(store, fh, ensure_ascii=False, indent=1, sort_keys=True)
        fh.write("\n")


def blocking(store, card):
    """Unresolved factual findings against this exact version of this card.

    A card nobody has checked does not block — that is what --status is for.
    An edited card has a new hash, so a previous override cannot follow it.
    """
    rec = store.get(card_hash(card))
    if not rec or rec.get("override"):
        return []
    return [f for f in rec.get("findings", []) if f.get("severity") in BLOCKS]
