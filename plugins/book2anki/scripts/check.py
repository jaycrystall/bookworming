#!/usr/bin/env python3
"""
check.py — run the structure detector over a shelf of books and report how it
did, without building a deck or touching spaCy.

    python3 check.py ~/Books
    python3 check.py ~/Books/*.epub --verbose

This exists so that "does the skill work on books it has never seen" is a thing
you can answer yourself, on your own library, in seconds — rather than
something that has to be re-improvised each time. The detector has no knowledge
of any particular book, publisher or shop, so the only honest way to find its
blind spots is to point it at books it was not written against.

What the columns mean, and what makes a book suspicious:

    units      how many chapters were found
    median     typical chapter length in words
    min/max    the extremes; a max far above the median means one "chapter"
               swallowed something much bigger
    matter     apparatus pages kept out of the chapter numbering
    ?          a marker when something looks off

Stdlib only.
"""
# Drop this dir from sys.path so it can't shadow stdlib. See build_deck.py.
import os as _os, sys as _sys
_HERE = _os.path.realpath(_os.path.dirname(__file__))
_sys.path[:] = [p for p in _sys.path
                if _os.path.realpath(p or _os.getcwd()) != _HERE]
del _os, _sys, _HERE

import argparse, glob, hashlib, importlib.util, os, statistics, sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_sp = importlib.util.spec_from_file_location("book_source",
                                             os.path.join(_HERE, "book_source.py"))
bs = importlib.util.module_from_spec(_sp)
sys.modules.setdefault("book_source", bs)
_sp.loader.exec_module(bs)

# What "looks off" means. Not tuned against any book list: these are the shapes
# that make a chapter useless for study, whatever the book.
FEW_UNITS = 5          # too few to order study by chapter
TINY_MEDIAN = 450      # subsections, not chapters
TINY_UNIT = 120        # a fragment among real chapters
LOPSIDED = 8           # max/median: something much bigger hid inside one unit


def expand(paths):
    out = []
    for p in paths:
        if os.path.isdir(p):
            out += sorted(glob.glob(os.path.join(p, "**", "*.epub"), recursive=True))
        else:
            out += sorted(glob.glob(p))
    return [p for p in out if p.lower().endswith(".epub")]


def diagnose(book):
    w = [u.words for u in book.units]
    med = statistics.median(w) if w else 0
    why = []
    if book.method == "single":
        why.append("no structure found at all")
    if len(book.units) < FEW_UNITS:
        why.append(f"only {len(book.units)} units")
    if med and med < TINY_MEDIAN:
        why.append(f"median {int(med)} words looks like subsections")
    if w and med and max(w) / med >= LOPSIDED:
        why.append(f"one unit is {int(max(w)/med)}x the median")
    if w and min(w) < TINY_UNIT:
        why.append(f"smallest unit is {min(w)} words")
    filenames = [u.label for u in book.units
                 if u.label and u.label.lower().endswith((".html", ".xhtml"))]
    if filenames:
        why.append(f"{len(filenames)} unit(s) named after a file")
    return med, why


# ----------------------------------------------------------------- golden file
# The books themselves are never recorded — only the three numbers each one
# produces, which is enough to make a change in the scoring announce itself
# instead of being discovered on the next book. Where such a file lives is
# the caller's business: this repository keeps one outside the plugin and
# out of git, because a baseline describes one particular shelf.
MEDIAN_TOLERANCE = 0.02     # rendering and whitespace drift, not a real change
KEY_LENGTH = 12             # hex chars of sha256; plenty for a personal shelf


def content_key(path):
    """First 12 hex chars of the file's SHA-256, read in chunks.

    Titles and filenames are not identity: two shelf copies of the same book
    can have different filenames, and two different books can share a title
    (an "Uncut Edition", a duplicate download). The file's bytes are what the
    detector actually scores, so they are what the golden file is keyed on —
    a book keeps its baseline across renames and folder moves, and
    re-downloading a book drops it out of the file visibly rather than
    silently inheriting another book's numbers.
    """
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:KEY_LENGTH]


def observed(book):
    w = [u.words for u in book.units]
    return {"method": book.method,
            "units": len(w),
            "median": int(statistics.median(w)) if w else 0}


def load_expected(path):
    out = {}
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.rstrip("\n")
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            key, title, method, units, median = line.split("\t")
            out[key] = {"title": title, "method": method,
                        "units": int(units), "median": int(median)}
    return out


def compare(obs, exp):
    drift = []
    if obs["method"] != exp["method"]:
        drift.append(f"method {exp['method']} -> {obs['method']}")
    if obs["units"] != exp["units"]:
        drift.append(f"units {exp['units']} -> {obs['units']}")
    if exp["median"] and abs(obs["median"] - exp["median"]) / exp["median"] > MEDIAN_TOLERANCE:
        drift.append(f"median {exp['median']} -> {obs['median']}")
    return drift


def match_expected(seen, exp):
    """Compare every scanned book against the golden file.

    A golden file is worth curating rather than filling, so most books a run
    scans are expected to have no entry in it at all. That case (`unpinned`)
    is therefore summarised once, the same shape as `missing` below it, rather
    than reported per book — a hundred cleanly-splitting books scanned against
    a couple of dozen recorded ones should not bury the one line that matters
    (drift, or none) under a hundred "not pinned" lines.

    Returns (drifted, unpinned, missing):
      drifted  — [(title, [drift descriptions])] for books whose numbers moved
      unpinned — titles this run scanned that have no golden entry
      missing  — titles in the golden file that this run did not scan
    """
    drifted, unpinned = [], []
    for key, obs in sorted(seen.items(), key=lambda kv: kv[1]["title"]):
        title = obs["title"]
        if key not in exp:
            unpinned.append(title)
            continue
        d = compare(obs, exp[key])
        if d:
            drifted.append((title, d))
    missing = sorted(exp[k]["title"] for k in exp if k not in seen)
    return drifted, unpinned, missing


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+", help="epub files, globs, or a directory")
    ap.add_argument("-v", "--verbose", action="store_true",
                    help="also list the first few chapter names per book")
    ap.add_argument("--expect", metavar="TSV",
                    help="compare against committed numbers; drift is a failure")
    ap.add_argument("--write-expect", metavar="TSV",
                    help="write the current numbers as the new golden file")
    a = ap.parse_args()

    files = expand(a.paths)
    if not files:
        sys.exit("no .epub files found")

    print(f"{'book':<40}{'tier':<20}{'units':>6}{'median':>8}{'min':>7}{'max':>8}{'mat':>5}  ?")
    suspicious, close, failed = [], [], []
    seen = {}
    duplicates = 0
    for f in files:
        title = (bs.epub_meta(f).get("title") or os.path.basename(f))[:38]
        try:
            book = bs.load(f, verbose=False)
        except Exception as e:
            print(f"{title:<40}FAILED  {type(e).__name__}: {e}")
            failed.append((title, str(e)))
            continue
        w = [u.words for u in book.units]
        med, why = diagnose(book)
        # Identity is the file's bytes, not the title: two shelf copies of the
        # same book hash the same and are one golden entry, correctly: they
        # are the same book. Two different books that happen to share a
        # (truncated) title hash differently and never collide.
        key = content_key(f)
        if key in seen:
            duplicates += 1
        else:
            seen[key] = {"title": title, **observed(book)}
        cc = bs.close_calls(book.scores)
        mark = ("!" if why else "") + ("~" if cc else "")
        print(f"{title:<40}{book.method[:19]:<20}{len(w):>6}{int(med):>8}"
              f"{min(w):>7}{max(w):>8}{len(book.matter):>5}  {mark}")
        if why:
            suspicious.append((title, why))
        if cc:
            close.append((title, book, cc))
        if a.verbose:
            print("      " + " | ".join(u.label[:26] for u in book.units[:4]))

    print(f"\n{len(files)} book(s): {len(suspicious)} suspicious, "
          f"{len(close)} with a close call, {len(failed)} failed to parse")
    if duplicates:
        print(f"{duplicates} duplicate file(s) collapsed to an existing golden entry "
              f"(same content, found under another name or folder)")

    if suspicious:
        print("\n! worth a look — the split may not be usable for chapter-ordered study:")
        for title, why in suspicious:
            print(f"   {title}\n      {'; '.join(why)}")
        print("   Levers: [source] min_unit_words, method, chapter_pattern.")

    if close:
        print("\n~ close calls — two splits the scorer cannot honestly separate:")
        for title, book, cc in close:
            top = book.scores[0]
            print(f"   {title}: chose {book.method} ({top['n']} units of ~{top['median']} words)")
            for r in cc:
                print(f"      also plausible: {r['method']} "
                      f"({r['n']} units of ~{r['median']} words) — "
                      f"[source] method = \"{bs.override_for(r['method'])}\"")

    if a.write_expect:
        with open(a.write_expect, "w", encoding="utf-8") as fh:
            fh.write("# key\ttitle\tmethod\tunits\tmedian\n")
            fh.write("# Written by check.py --write-expect. The epubs are not in the\n"
                     "# repo; these are the numbers they produced. `key` is the first 12\n"
                     "# hex characters of the file's SHA-256: identity is the file's\n"
                     "# content, so a book keeps its baseline across renames and folder\n"
                     "# moves, and re-downloading a book drops it out of this file\n"
                     "# visibly rather than silently inheriting another book's numbers.\n"
                     "# `title` is for humans reading this file; only `key` is looked up.\n"
                     "# Regenerate only when a detection change is intended, and say so\n"
                     "# in the commit.\n")
            for key in sorted(seen):
                r = seen[key]
                fh.write(f"{key}\t{r['title']}\t{r['method']}\t{r['units']}\t{r['median']}\n")
        print(f"\nwrote {len(seen)} book(s) to {a.write_expect}")

    drifted = []
    if a.expect:
        exp = load_expected(a.expect)
        drifted, unpinned, missing = match_expected(seen, exp)
        if unpinned:
            print(f"\n? {len(unpinned)} scanned book(s) are not pinned in {a.expect} "
                  f"(a curated corpus does not cover every book on the shelf — this is "
                  f"expected, not a problem; add one deliberately with --write-expect "
                  f"if it belongs): " + ", ".join(unpinned[:5]))
        if missing:
            print(f"\n? {len(missing)} book(s) in {a.expect} were not scanned: "
                  + ", ".join(missing[:5]))
        if drifted:
            print("\nx detection drifted since the golden file was written:")
            for title, d in drifted:
                print(f"   {title}: {'; '.join(d)}")
            print("   If the change was intended, rerun with --write-expect and say so\n"
                  "   in the commit message.")
        else:
            print(f"\nno drift against {a.expect}")

    return 1 if (failed or drifted) else 0


if __name__ == "__main__":
    sys.exit(main())
