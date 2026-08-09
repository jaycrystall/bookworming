#!/usr/bin/env python3
"""
build_deck.py — lint the cards, pull quotes and statistics out of the EPUB,
write the .apkg. The only command you run while iterating.

    python3 build_deck.py --config book.toml
    python3 build_deck.py --config book.toml --preview out/preview.html

Card data lives in `cards/*.py`, each module exposing `CARDS: list[dict]`.
Book quotes are never stored in those modules — they are pulled from your own
copy of the EPUB at build time, so the deck is reproducible from source without
the source ever containing the book.

Needs genanki. Everything else is stdlib.
"""
# Python puts a script's own directory at sys.path[0]. This directory holds
# select.py, which shadows the standard library's `select` — genanki reaches it
# through cached_property, asyncio, socket and selectors, and the build died on
# it. Siblings here are loaded by absolute path with importlib and never need
# the directory on sys.path, so drop it rather than renaming around the clash.
import os as _os, sys as _sys
_HERE = _os.path.realpath(_os.path.dirname(__file__))
_sys.path[:] = [p for p in _sys.path
                if _os.path.realpath(p or _os.getcwd()) != _HERE]
del _os, _sys, _HERE

import argparse, importlib.util, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))


def _load(name, path=None):
    sp = importlib.util.spec_from_file_location(name, path or os.path.join(HERE, name + ".py"))
    m = importlib.util.module_from_spec(sp); sys.modules.setdefault(name, m)
    try: sp.loader.exec_module(m)
    except SystemExit: pass
    return m


an = _load("analyse")
bs = _load("book_source")
fq = _load("fill_quotes")
st = _load("add_stats")
rn = _load("build_apkg")
ci = _load("cards_io")
vf = _load("verify")
load_cards = ci.load_cards          # re-exported: callers and tests are unchanged

VERDICTS = "safe to use / use with care / recognition only / mixed"
DEFAULT_CLOZE = {"levels": ["C1", "C2"], "tags": ["trap::"]}


def lint(cards):
    bad = 0
    for c in cards:
        w, where = c.get("Word", "?"), c.get("_src", "?")

        def err(msg):
            nonlocal bad; bad += 1
            print(f"  [{where}] {w}: {msg}", file=sys.stderr)

        for f in ("POS_IPA", "Definition_EN", "Translation_RU", "Examples", "Level"):
            if not (c.get(f) or "").strip(): err(f"empty {f}")
        if c.get("Level") not in ("A2", "B1", "B2", "C1", "C2"):
            err(f"level {c.get('Level')!r}")
        if c.get("Register") and not rn.verdict(c["Register"]):
            err(f"register must start with one of: {VERDICTS}")
        en = [x for x in (c.get("Examples") or "").split("\n") if x.strip()]
        if len(en) < 3: err(f"{len(en)} examples, expected at least 3")
        for gone, why in (("Examples_RU", "the card never showed it"),
                          ("Etymology", "the block was removed from the card")):
            if c.get(gone):
                err(f"{gone} is no longer a field — {why}; delete it")
        if not re.search(r"/.+/", c.get("POS_IPA") or ""): err("no IPA in POS_IPA")
        for f in ("Book_Sentence", "Book_Sentence_2"):
            if (c.get(f) or "").strip():
                err(f"{f} is set in the source — book text must not be stored in cards/")
    print(f"  {bad} problem(s)", file=sys.stderr)
    return bad


def gate(cards, book_dir):
    """Cards whose current text carries an unresolved factual finding.

    Unverified is not blocked — `verify.py --status` is where that shows up.
    What blocks is a checker having said, of this exact text, that something in
    it is false, with nobody having answered.
    """
    out = []
    for c in cards:
        store = vf.load_store(vf.store_path(book_dir, vf.slice_of(c)))
        for f in vf.blocking(store, c):
            out.append((c["Word"], f["claim"]))
    return out


def enrich(cards, cfg, quotes=True, retag=True):
    print("parsing book ...", file=sys.stderr)
    book = bs.load(cfg["book"]["epub"], cfg)
    units = book.units

    lo, hi = cfg["quotes"]["min_words"], cfg["quotes"]["max_words"]
    want   = int(cfg["quotes"]["count"])
    look_ahead = int(cfg["quotes"].get("look_ahead", 0))
    prefix = cfg["deck"]["tag_prefix"]
    uword  = cfg["deck"].get("unit_word", "ch.")
    noq = nostat = 0

    for c in cards:
        # Statistics first: the quote must not come from later than the chapter
        # where the word first appears, and that chapter is what scan() finds.
        n, chs = st.scan(units, c["Word"])
        if n:
            c["Stat_First"] = st.first_label(units, chs[0], uword)
            c["Stat_Freq"] = st.fmt_freq(n, chs, units, 8, uword)
            if retag:
                num = st.display_number(units, chs[0])
                suffix = f"{int(num):02d}" if num.isdigit() else f"{chs[0]:02d}"
                tags = [t for t in (c.get("Tags") or "").split()
                        if not re.fullmatch(r"\w+::ch\d+", t)]
                c["Tags"] = " ".join(tags + [f"{prefix}::ch{suffix}"])
        else:
            c["Stat_First"] = c["Stat_Freq"] = ""
            nostat += 1
            print(f"  no occurrences: {c['Word']}", file=sys.stderr)

        # A quote from twenty chapters ahead spoils the book it is meant to help
        # you read. Restrict the search to the chapter the word first appears in,
        # so the sentence is one you are about to reach rather than one you have
        # not earned yet.
        got = []
        if quotes and n:
            limit = chs[0] + look_ahead
            visible = [u for u in units if u.index <= limit]
            got = fq.pick(visible, c["Word"], [chs[0]], lo, hi, want=want)
        for i in range(want):
            key = "Book_Sentence" if i == 0 else f"Book_Sentence_{i+1}"
            c[key] = got[i] if i < len(got) else ""
        if quotes and n and not got:
            noq += 1
            print(f"  no quote in {c['Stat_First']}: {c['Word']}", file=sys.stderr)

        if not c.get("Cloze_On"):
            c["Cloze_On"] = "1" if (c.get("Level") in cfg["cloze"]["levels"]
                                    or any(t in (c.get("Tags") or "")
                                           for t in cfg["cloze"]["tags"])) else ""
    print(f"  quotes missing for {noq}, statistics missing for {nostat}"
          + ("" if quotes else "  (quotes skipped: --no-quotes)"), file=sys.stderr)
    return cards


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="book.toml")
    ap.add_argument("-o", "--out", default=None)
    ap.add_argument("--preview", default=None,
                    help="also write HTML previews: this path for the recognition "
                         "cards and <name>.gap.html for the gap cards")
    ap.add_argument("--preview-gap", default=None)
    ap.add_argument("--flat", action="store_true", help="do not fold the tail into DETAILS")
    ap.add_argument("--no-cloze", action="store_true")
    ap.add_argument("--no-quotes", action="store_true",
                    help="statistics only; gap cards fall back to the first example")
    ap.add_argument("--strict", action="store_true")
    a = ap.parse_args()

    cfg = an.load_config(a.config)
    cfg.setdefault("cloze", {})
    for k, v in DEFAULT_CLOZE.items(): cfg["cloze"].setdefault(k, v)
    # One source of truth for what the book is called: the config if it says
    # something, otherwise the epub's own metadata, and only then a placeholder.
    meta = bs.epub_meta(cfg["book"]["epub"])
    d = cfg.setdefault("deck", {})
    if not (d.get("name") or "").strip():
        d["name"] = ((cfg["book"].get("title") or "").strip()
                     or meta.get("title", "").strip() or "Vocabulary")
    d.setdefault("gap", "::Gap")
    if not (d.get("tag_prefix") or "").strip():
        d["tag_prefix"] = re.sub(r"\W+", "", d["name"].lower())[:12] or "book"

    cards = load_cards(os.path.join(cfg["_dir"], "cards"))
    print(f"{len(cards)} cards loaded", file=sys.stderr)
    if not cards: sys.exit("no cards found in cards/")
    if lint(cards) and a.strict: sys.exit("lint failed")

    try:
        blocked = gate(cards, cfg["_dir"])
    except ValueError as e:
        sys.exit(str(e))
    if blocked:
        print(f"\n{len(blocked)} card(s) blocked by verification:", file=sys.stderr)
        for word, claim in blocked[:20]:
            print(f"  {word}: {claim}", file=sys.stderr)
        if len(blocked) > 20:
            print(f"  ... and {len(blocked) - 20} more", file=sys.stderr)
        sys.exit("build refused. Fix the card, or record why the finding is wrong:\n"
                 "    python3 <plugin>/scripts/verify.py --config book.toml "
                 "--override <word> --reason \"...\"")

    enrich(cards, cfg, quotes=not a.no_quotes)

    out = a.out or os.path.join(cfg["_dir"], "out",
                                re.sub(r"\W+", "-", d["tag_prefix"]).strip("-") + ".apkg")
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    rn.build(cards, out, deck=d["name"], gap_deck=d["gap"], flat=a.flat,
             no_cloze=a.no_cloze, tag_prefix=d["tag_prefix"])

    if a.preview:
        pv = _load("preview")
        pv.write(cards, a.preview, flat=a.flat, gap_out=a.preview_gap, deck=d["name"])


if __name__ == "__main__":
    main()
