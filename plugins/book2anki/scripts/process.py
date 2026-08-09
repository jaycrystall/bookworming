#!/usr/bin/env python3
"""
process.py — turn approved words into a work order for card generation.

    python3 process.py --config book.toml

This is the seam between the two halves of the pipeline, and it exists because
the two halves want opposite things.

Vetting is grouped **by level**: a hundred B1 words in a row is one decision
repeated, and goes fast. A mixed file makes you re-aim at every line.

Generation is grouped **by chapter**, because the deck exists to let the book be
read in order. Studying a slice should mean being able to read the chapter it
came from.

So this step re-groups, and while it has all the approved words in hand it also
does the work that otherwise leaks into the generation loop: it picks every
quote once, in bulk, and writes the plan. After it runs, a card writer needs
nothing but its own slice — no EPUB, no profile, no other slice.

Idempotent: run it after every vetting batch. Words that already have a card are
skipped, and existing slices are left alone.

Stdlib only.
"""
# Drop this dir from sys.path so it can't shadow stdlib. See build_deck.py.
import os as _os, sys as _sys
_HERE = _os.path.realpath(_os.path.dirname(__file__))
_sys.path[:] = [p for p in _sys.path
                if _os.path.realpath(p or _os.getcwd()) != _HERE]
del _os, _sys, _HERE

import argparse, glob, importlib.util, json, os, re, sys

_HERE = os.path.dirname(os.path.abspath(__file__))


def _load(name):
    sp = importlib.util.spec_from_file_location(name, os.path.join(_HERE, name + ".py"))
    m = importlib.util.module_from_spec(sp)
    sys.modules.setdefault(name, m)
    sp.loader.exec_module(m)
    return m


an = _load("analyse")
bs = _load("book_source")
fq = _load("fill_quotes")
st_stats = _load("add_stats")
state = _load("state")

POSABBR = {"NOUN": "n", "VERB": "v", "ADJ": "adj", "ADV": "adv", "PHRASAL": "phr"}


def written_words(cards_dir):
    out = set()
    for path in glob.glob(os.path.join(cards_dir, "**", "*.py"), recursive=True):
        if os.path.basename(path).startswith("_"):
            continue
        try:
            mod = _load_path("cards_" + re.sub(r"\W+", "_", path), path)
        except Exception:
            continue
        for c in getattr(mod, "CARDS", []):
            out.add(c["Word"].strip().lower())
    return out


def _load_path(name, path):
    sp = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(sp)
    sys.modules.setdefault(name, m)
    sp.loader.exec_module(m)
    return m


def chapter_span(rows):
    """A label for the folder: 'ch07' or 'ch07-09'."""
    lo = min(r["first"] for r in rows)
    hi = max(r["first"] for r in rows)
    return f"ch{lo:02d}" if lo == hi else f"ch{lo:02d}-{hi:02d}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="book.toml")
    ap.add_argument("--slice", type=int, default=None,
                    help="words per slice; default from [generate] slice")
    a = ap.parse_args()

    cfg = an.load_config(a.config)
    root = cfg["_dir"]
    size = a.slice or int(cfg.get("generate", {}).get("slice", 35))
    lo = int(cfg["quotes"]["min_words"])
    hi = int(cfg["quotes"]["max_words"])
    want = int(cfg["quotes"]["count"])
    ahead = int(cfg["quotes"].get("look_ahead", 0))

    prof = json.load(open(os.path.join(root, "profile.json"), encoding="utf-8"))
    pool = {r["word"]: r for r in prof["pool"]}
    approved = state.in_state(os.path.join(root, "state.log"), "approved")
    done = written_words(os.path.join(root, "cards"))
    todo = sorted((pool[w] for w in approved if w in pool and w not in done),
                  key=lambda r: (r["first"] or 999, -r["n"], r["word"]))
    if not todo:
        print("nothing approved and unwritten — vet a batch first", file=sys.stderr)
        return 0
    print(f"{len(approved)} approved, {len(done)} already written, "
          f"{len(todo)} to plan", file=sys.stderr)

    print("parsing book for quotes ...", file=sys.stderr)
    book = bs.load(cfg["book"]["epub"], cfg, verbose=False)
    units = book.units

    plan_path = os.path.join(root, "plan.tsv")
    existing = []
    if os.path.exists(plan_path):
        import csv as _csv
        with open(plan_path, encoding="utf-8", newline="") as fh:
            existing = list(_csv.DictReader(fh, delimiter="\t"))
    seq = len(existing)

    rows, noq = list(existing), 0
    for i in range(0, len(todo), size):
        chunk = todo[i:i + size]
        seq += 1
        span = chapter_span(chunk)
        d = os.path.join(root, "gen", span)
        os.makedirs(d, exist_ok=True)
        sid = f"slice-{seq:02d}"
        wpath = os.path.join(d, f"{sid}.words")
        qpath = os.path.join(d, f"{sid}.quotes.json")

        quotes = {}
        with open(wpath, "w", encoding="utf-8") as fh:
            fh.write(f"# {sid} — {len(chunk)} words, {span}\n")
            fh.write("# word / pos / level / freq / chapter / flags\n")
            for r in chunk:
                n, chs = st_stats.scan(units, r["word"])
                got = []
                if n:
                    limit = chs[0] + ahead
                    got = fq.pick([u for u in units if u.index <= limit],
                                  r["word"], [chs[0]], lo, hi, want=want)
                quotes[r["word"]] = got
                noq += not got
                flags = " ".join(f for f in r["flags"] if not f.startswith("review-"))
                mark = "quote:none" if not got else "quote:ok"
                fh.write(f"{r['word']:<22}{POSABBR.get(r['pos'], r['pos']):<5}"
                         f"{r['level']:<4}{r['n']:>4}x  ch{r['first']:<4}{mark:<12}"
                         f"{flags}\n")
        json.dump(quotes, open(qpath, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

        rows.append({"slice": sid, "words_file": os.path.relpath(wpath, root),
                     "quotes_file": os.path.relpath(qpath, root),
                     "out_file": f"cards/{span}/{sid}.py", "n": str(len(chunk)),
                     "chapters": span.replace("ch", ""), "status": "todo",
                     "claimed": ""})

    pl = _load("plan")
    pl.save(plan_path, rows)
    new = len(rows) - len(existing)
    print(f"{new} new slice(s) of up to {size}; plan has {len(rows)} rows", file=sys.stderr)
    print(f"  {noq} word(s) without a usable quote in their own chapter", file=sys.stderr)
    print(f"  -> {plan_path}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
