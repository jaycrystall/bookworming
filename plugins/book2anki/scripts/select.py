#!/usr/bin/env python3
"""
select.py — pick the next batch of words and record what you struck out.

Two directions.

  Emit a batch to vet:
      python3 select.py --config book.toml --emit 300

  Read it back once you have edited it:
      python3 select.py --config book.toml --accept batches/01.words

The emitted file is meant to be edited in your editor, not in a chat window:

    + presently    adv  B2   31x  ch3   quote:ok
    - notion       n    B1   22x  ch5   quote:ok      # already know it
      fret         v    C1   14x  ch12  quote:none

The leading mark is the decision. `+` goes on to the cards, `-` or a deleted
line is struck and never offered again — recorded in state.log with the batch
and the reason, so `state.py --unstrike <word>` puts it back. Lines flagged for review
carry the reason at the end of the line — read those before you decide.

Stdlib only.
"""
# Drop this dir from sys.path so it can't shadow stdlib. See build_deck.py.
import os as _os, sys as _sys
_HERE = _os.path.realpath(_os.path.dirname(__file__))
_sys.path[:] = [p for p in _sys.path
                if _os.path.realpath(p or _os.getcwd()) != _HERE]
del _os, _sys, _HERE

import argparse, glob, importlib.util, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))


def _load(name, path=None):
    sp = importlib.util.spec_from_file_location(name, path or os.path.join(HERE, name + ".py"))
    m = importlib.util.module_from_spec(sp); sys.modules.setdefault(name, m)
    try: sp.loader.exec_module(m)
    except SystemExit: pass
    return m


an = _load("analyse")
fq = _load("fill_quotes")
bs = _load("book_source")
st = _load("state")

POSABBR = {"NOUN": "n", "VERB": "v", "ADJ": "adj", "ADV": "adv", "PHRASAL": "phr"}


def written_words(cards_dir):
    """Words that already have a card, read straight from the card modules."""
    out = set()
    for path in sorted(glob.glob(os.path.join(cards_dir, "*.py"))):
        if os.path.basename(path).startswith("_"): continue
        try:
            mod = _load("cards_" + os.path.basename(path)[:-3], path)
        except Exception as e:
            print(f"  cannot read {path}: {e}", file=sys.stderr); continue
        for c in getattr(mod, "CARDS", []):
            out.add(c["Word"].strip().lower())
    return out


def state_path(cfg):
    return os.path.join(cfg["_dir"], "state.log")


def emit(cfg, n, out_path, check_quotes=True):
    prof = json.load(open(os.path.join(cfg["_dir"], "profile.json"), encoding="utf-8"))
    sp = state_path(cfg)
    st.import_known_words(sp, os.path.join(cfg["_dir"], "known.words"))
    done = written_words(os.path.join(cfg["_dir"], "cards"))
    skip = st.unavailable(sp)
    # Words outside [select] levels are not "thrown away", they are outside the
    # range you asked for — widen `levels` in book.toml to see them. Only words
    # a filter judged are shown pre-struck.
    pool = [r for r in prof["pool"]
            if "out-of-range-level" not in r.get("flags", [])
            and r["word"] not in done and r["word"] not in skip]

    order = cfg["select"]["order"]
    if order == "chapter":
        pool.sort(key=lambda r: (r["first"] or 999, -r["n"], r["word"]))
    elif order == "level":
        rank = {l: i for i, l in enumerate(an.ORDER)}
        pool.sort(key=lambda r: (-rank.get(r["level"], 0), -r["n"], r["word"]))
    else:
        pool.sort(key=lambda r: (-r["n"], r["word"]))
    # N counts the words actually being proposed. Pre-struck words are not
    # proposals, so they ride along in their own section rather than eating the
    # batch — visible, but not in the way.
    proposed = [r for r in pool if r.get("mark", "+") == "+"][:n]
    span = max((r["first"] or 0) for r in proposed) if proposed else 0
    struck = [r for r in pool if r.get("mark") == "-" and (r["first"] or 0) <= span]
    batch = proposed + struck

    quotes = {}
    if check_quotes and batch:
        print("checking quote availability ...", file=sys.stderr)
        book = bs.load(cfg["book"]["epub"], cfg)
        lo, hi = cfg["quotes"]["min_words"], cfg["quotes"]["max_words"]
        want = int(cfg["quotes"]["count"])
        ahead = int(cfg["quotes"].get("look_ahead", 0))
        # The units must be restricted, not merely hinted. `pick`'s hints only
        # break ties, so passing the whole book answers "is this word quotable
        # anywhere", while the build may only quote the chapter of first
        # appearance. That gap read as 1 word without a quote where `process`
        # then found 9, and it is widest on a first batch drawn from a short
        # opening chapter.
        for r in batch:
            limit = (r["first"] or 0) + ahead
            got = fq.pick([u for u in book.units if u.index <= limit],
                          r["word"], [r["first"]], lo, hi, want=want)
            quotes[r["word"]] = len(got)

    pre = len(struck)
    lines = [
        f"# {prof['book']} — {len(proposed)} words proposed",
        f"# pool remaining after this batch: {len(pool) - len(batch)}",
        "#",
        "#   +  keep, write a card        -  strike it, recorded in state.log",
        "#   a deleted line counts as a skip",
        "#",
        "# mark  word          pos  lvl  freq  unit   quotes   notes",
    ]
    for r in proposed:
        q = quotes.get(r["word"])
        qs = "quote:none" if q == 0 else ("quote:one" if q == 1 else "quote:ok")
        note = ("  # " + " ".join(r["flags"])) if r["flags"] else ""
        # A phrasal verb's level is neither looked up nor estimated — no
        # bundled wordlist carries phrasal verbs, so it is whatever
        # `[phrasal] level` says. Saying so is the difference between a
        # reader trusting the C1 on `pick up` and questioning it.
        if r["phrasal"]:
            note += (" " if note else "  # ") + "level-assumed"
        elif not r["listed"]:
            note += (" " if note else "  # ") + "level-estimated"
        lines.append(f"{r.get('mark', '+')} {r['word']:<20} "
                     f"{POSABBR.get(r['pos'], r['pos']):<4} "
                     f"{r['level']:<4} {r['n']:>3}x  u{r['first']:<3} {qs:<11}{note}")
    if struck:
        lines += ["",
                  f"# ---- {len(struck)} word(s) a filter would have thrown away ----",
                  "# Nothing was removed for you. They are marked '-' with the reason at",
                  "# the end of the line; flip any back to '+' if you disagree, or leave",
                  "# the block alone and they are struck.",
                  ""]
        for r in struck:
            q = quotes.get(r["word"])
            qs = "quote:none" if q == 0 else ("quote:one" if q == 1 else "quote:ok")
            note = ("  # " + " ".join(r["flags"])) if r["flags"] else ""
            lines.append(f"- {r['word']:<20} {POSABBR.get(r['pos'], r['pos']):<4} "
                         f"{r['level']:<4} {r['n']:>3}x  u{r['first'] or 0:<3} {qs:<11}{note}")
    # Recording the offer is what lets every batch be emitted before any of them
    # is marked: without it, a second emit would hand back the same words.
    st.record(state_path(cfg), [(r["word"], "offered", "vet",
                                 os.path.basename(out_path), "") for r in batch])
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    open(out_path, "w", encoding="utf-8").write("\n".join(lines) + "\n")

    flagged = sum(1 for r in batch if r["flags"])
    # Counted and named separately because the file annotates both in the same
    # column: reporting only `flagged` sent a reader looking for seven marked
    # lines and finding sixteen.
    unlisted = sum(1 for r in proposed if r["phrasal"] or not r["listed"])
    noq = sum(1 for v in quotes.values() if v == 0)
    print(f"{len(proposed)} proposed + {pre} pre-struck -> {out_path}", file=sys.stderr)
    print(f"  {flagged} carry a flag, {unlisted} with a level no wordlist confirms, "
          f"{noq} without a usable quote in their own chapter", file=sys.stderr)
    print(f"  {len(pool) - len(batch)} left in the pool", file=sys.stderr)
    return out_path


LINE = re.compile(r"^\s*([+-]?)\s*([A-Za-z][A-Za-z' -]*?)\s{2,}")


def accept(cfg, path):
    """Split an edited batch file into approved words and permanent skips."""
    prof = json.load(open(os.path.join(cfg["_dir"], "profile.json"), encoding="utf-8"))
    by_word = {r["word"]: r for r in prof["pool"]}
    offered = set()
    approved, skipped = [], []
    for raw in open(path, encoding="utf-8"):
        if raw.lstrip().startswith("#") or not raw.strip(): continue
        m = LINE.match(raw)
        if not m:
            print(f"  cannot parse: {raw.rstrip()}", file=sys.stderr); continue
        mark, word = m.group(1), m.group(2).strip().lower()
        offered.add(word)
        (approved if mark == "+" else skipped).append(word)

    # words that were in the emitted batch but no longer in the file were deleted
    orig = path + ".orig"
    if os.path.exists(orig):
        for raw in open(orig, encoding="utf-8"):
            m = LINE.match(raw) if not raw.lstrip().startswith("#") else None
            if m:
                w = m.group(2).strip().lower()
                if w not in offered: skipped.append(w)

    sp = state_path(cfg)
    batch = os.path.basename(path)
    st.record(sp, [(w, "approved", "process", batch, "") for w in approved]
                + [(w, "struck", "process", batch, "") for w in skipped])

    out = os.path.splitext(path)[0] + ".approved"
    with open(out, "w", encoding="utf-8") as fh:
        for w in approved:
            r = by_word.get(w, {})
            fh.write(f"{w}\t{r.get('pos','')}\t{r.get('level','')}\t"
                     f"{r.get('n','')}\t{r.get('first','')}\n")
    print(f"{len(approved)} approved -> {out}", file=sys.stderr)
    print(f"{len(skipped)} struck -> {sp}  "
          f"(restore any with: state.py --unstrike <word>)", file=sys.stderr)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="book.toml")
    ap.add_argument("--emit", type=int, nargs="?", const=-1, metavar="N",
                    help="write the next N words to vet (default: [select] batch)")
    ap.add_argument("--accept", metavar="FILE", help="read an edited batch file back")
    ap.add_argument("-o", "--out", default=None)
    ap.add_argument("--no-quote-check", action="store_true")
    a = ap.parse_args()
    cfg = an.load_config(a.config)
    if a.emit:
        count = a.emit if a.emit > 0 else int(cfg["select"].get("batch", 300))
        d = os.path.join(cfg["_dir"], "batches")
        os.makedirs(d, exist_ok=True)
        seq = len(glob.glob(os.path.join(d, "*.words"))) + 1
        out = a.out or os.path.join(d, f"{seq:02d}.words")
        emit(cfg, count, out, check_quotes=not a.no_quote_check)
        import shutil; shutil.copy(out, out + ".orig")   # to detect deleted lines
    elif a.accept:
        accept(cfg, a.accept)
    else:
        ap.error("pass --emit N or --accept FILE")


if __name__ == "__main__":
    main()
