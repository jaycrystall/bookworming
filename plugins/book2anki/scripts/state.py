#!/usr/bin/env python3
"""
state.py — what has happened to each word, written down rather than inferred.

    python3 state.py                        counts by state
    python3 state.py --show fret            the history of one word
    python3 state.py --unstrike stereo      put a struck word back in the pool
    python3 state.py --list approved        every word in a state

Before this, a word was "gone" because a file with its card happened to exist,
and a struck word went into a flat list with no record of which batch struck it
or why. Two things followed: vetting could not be done ahead of generation,
because being offered left no trace; and a word struck by mistake could only be
recovered by hand-editing the list.

`state.log` is append-only TSV. It records only words that have **left** the
pool, so what is still available is the profile minus this file. The effective
state of a word is its last row, which makes both correction and history free:
restoring a word is one appended row, not an edit.

    word    state     step      batch          date              note
    stereo  offered   vet       b1/batch-01    2026-08-08T10:31
    stereo  struck    process   b1/batch-01    2026-08-08T11:29  already know
    stereo  pool      unstrike  -              2026-08-08T11:44  restored by hand

States, and who writes them:

    (available) --vet--> offered --process--> approved --generate--> written
                                        \\--> struck
                            struck --unstrike--> (available)

Stdlib only.
"""
# Drop this dir from sys.path so it can't shadow stdlib. See build_deck.py.
import os as _os, sys as _sys
_HERE = _os.path.realpath(_os.path.dirname(__file__))
_sys.path[:] = [p for p in _sys.path
                if _os.path.realpath(p or _os.getcwd()) != _HERE]
del _os, _sys, _HERE

import argparse, collections, csv, datetime, os, sys

COLS = ["word", "state", "step", "batch", "date", "note"]
GONE = ("offered", "approved", "struck", "written")
BACK = ("pool",)


def now():
    return datetime.datetime.now().replace(microsecond=0).isoformat()


def read(path):
    """Every row, in order."""
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8", newline="") as fh:
        return [r for r in csv.DictReader(fh, delimiter="\t") if r.get("word")]


def effective(path):
    """word -> its last row. The log is a history; this is the present."""
    out = {}
    for r in read(path):
        out[r["word"].strip().lower()] = r
    return out


def unavailable(path):
    """Words that must not be offered again."""
    return {w for w, r in effective(path).items() if r["state"] in GONE}


def in_state(path, state):
    return {w for w, r in effective(path).items() if r["state"] == state}


def record(path, rows):
    """Append (word, state, step, batch, note) tuples. Never rewrites."""
    new = not os.path.exists(path)
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    with open(path, "a", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLS, delimiter="\t",
                           quoting=csv.QUOTE_NONE, escapechar=None)
        if new:
            w.writeheader()
        stamp = now()
        for word, state, step, batch, note in rows:
            w.writerow({"word": str(word).strip().lower(), "state": state,
                        "step": step, "batch": batch or "-", "date": stamp,
                        "note": (note or "").replace("\t", " ")})
    return len(rows)


def import_known_words(path, legacy):
    """One-time migration from the old flat known.words list."""
    if not os.path.exists(legacy):
        return 0
    seen = effective(path)
    rows = []
    for line in open(legacy, encoding="utf-8"):
        w = line.split("#")[0].strip().lower()
        if w and w not in seen:
            rows.append((w, "struck", "import", "known.words",
                         "migrated from known.words"))
    if rows:
        record(path, rows)
    return len(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--state", default="state.log")
    ap.add_argument("--show", metavar="WORD")
    ap.add_argument("--unstrike", metavar="WORD")
    ap.add_argument("--list", metavar="STATE")
    ap.add_argument("--import-known", metavar="FILE")
    a = ap.parse_args()

    if a.import_known:
        n = import_known_words(a.state, a.import_known)
        print(f"imported {n} struck word(s) from {a.import_known}", file=sys.stderr)
        return 0
    if a.show:
        rows = [r for r in read(a.state) if r["word"] == a.show.strip().lower()]
        if not rows:
            print(f"{a.show}: still in the pool, nothing recorded")
            return 0
        for r in rows:
            print(f"  {r['date']}  {r['state']:<9}{r['step']:<10}{r['batch']:<16}{r['note']}")
        return 0
    if a.unstrike:
        w = a.unstrike.strip().lower()
        cur = effective(a.state).get(w)
        if cur is None:
            sys.exit(f"{w!r} was never recorded, so it is already available")
        if cur["state"] not in ("struck",):
            sys.exit(f"{w!r} is {cur['state']}, not struck — "
                     f"only a struck word can be put back")
        record(a.state, [(w, "pool", "unstrike", "-", "restored by hand")])
        print(f"{w} is back in the pool", file=sys.stderr)
        return 0
    if a.list:
        for w in sorted(in_state(a.state, a.list)):
            print(w)
        return 0

    c = collections.Counter(r["state"] for r in effective(a.state).values())
    total = sum(c.values())
    if not total:
        print("nothing recorded yet — every word is still in the pool")
        return 0
    for s in ("offered", "approved", "written", "struck", "pool"):
        if c[s]:
            print(f"  {s:<10}{c[s]:>6}")
    print(f"  {'—' * 14}\n  {'left the pool':<10}{sum(c[s] for s in GONE):>6}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
