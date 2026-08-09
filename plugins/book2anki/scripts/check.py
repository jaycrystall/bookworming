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
import argparse, glob, importlib.util, os, statistics, sys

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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+", help="epub files, globs, or a directory")
    ap.add_argument("-v", "--verbose", action="store_true",
                    help="also list the first few chapter names per book")
    a = ap.parse_args()

    files = expand(a.paths)
    if not files:
        sys.exit("no .epub files found")

    print(f"{'book':<40}{'tier':<20}{'units':>6}{'median':>8}{'min':>7}{'max':>8}{'mat':>5}  ?")
    suspicious, close, failed = [], [], []
    for f in files:
        name = (bs.epub_meta(f).get("title") or os.path.basename(f))[:38]
        try:
            book = bs.load(f, verbose=False)
        except Exception as e:
            print(f"{name:<40}FAILED  {type(e).__name__}: {e}")
            failed.append((name, str(e)))
            continue
        w = [u.words for u in book.units]
        med, why = diagnose(book)
        cc = bs.close_calls(book.scores)
        mark = ("!" if why else "") + ("~" if cc else "")
        print(f"{name:<40}{book.method[:19]:<20}{len(w):>6}{int(med):>8}"
              f"{min(w):>7}{max(w):>8}{len(book.matter):>5}  {mark}")
        if why:
            suspicious.append((name, why))
        if cc:
            close.append((name, book, cc))
        if a.verbose:
            print("      " + " | ".join(u.label[:26] for u in book.units[:4]))

    print(f"\n{len(files)} book(s): {len(suspicious)} suspicious, "
          f"{len(close)} with a close call, {len(failed)} failed to parse")

    if suspicious:
        print("\n! worth a look — the split may not be usable for chapter-ordered study:")
        for name, why in suspicious:
            print(f"   {name}\n      {'; '.join(why)}")
        print("   Levers: [source] min_unit_words, method, chapter_pattern.")

    if close:
        print("\n~ close calls — two splits the scorer cannot honestly separate:")
        for name, book, cc in close:
            top = book.scores[0]
            print(f"   {name}: chose {book.method} ({top['n']} units of ~{top['median']} words)")
            for r in cc:
                print(f"      also plausible: {r['method']} "
                      f"({r['n']} units of ~{r['median']} words) — "
                      f"[source] method = \"{bs.override_for(r['method'])}\"")

    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
