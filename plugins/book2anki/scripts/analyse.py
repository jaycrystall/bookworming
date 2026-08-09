#!/usr/bin/env python3
"""
analyse.py — profile a book once, so every later step is cheap.

    python3 analyse.py --config book.toml

Reads the EPUB named in the config, lemmatises it, maps every content word to a
CEFR level from the bundled wordlists, applies the junk filters, and writes:

    profile.json   the candidate pool, one record per word
    profile.md     a human-readable report

Requires spaCy and its small English model; this is the only step that does.

    pip install spacy wordfreq
    python3 -m spacy download en_core_web_sm

Everything downstream (select, build) is stdlib + genanki.
"""
# Drop this dir from sys.path so it can't shadow stdlib. See build_deck.py.
import os as _os, sys as _sys
_HERE = _os.path.realpath(_os.path.dirname(__file__))
_sys.path[:] = [p for p in _sys.path
                if _os.path.realpath(p or _os.getcwd()) != _HERE]
del _os, _sys, _HERE

import argparse, collections, csv, importlib.util, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")


def _load(name):
    sp = importlib.util.spec_from_file_location(name, os.path.join(HERE, name + ".py"))
    m = importlib.util.module_from_spec(sp); sys.modules.setdefault(name, m)
    try: sp.loader.exec_module(m)
    except SystemExit: pass
    return m


fq = _load("fill_quotes")
bs = _load("book_source")

# --------------------------------------------------------------------- config
DEFAULTS = {
    "source":  {"min_units": 3, "min_unit_words": 250, "chapter_pattern": None,
                "method": None, "matter_words": "count"},
    "select":  {"levels": ["B1", "B2", "C1", "C2"], "min_occurrences": 2,
                "order": "chapter", "batch": 100},
    # Filters never remove a word from the pool. They set the default mark in
    # the vetting file: a flagged word arrives as "-" instead of "+", with the
    # reason on the line. Everything stays visible and one keystroke reversible.
    "filters": {"auto_drop_ratio": 300.0, "review_ratio": 25.0,
                "min_length": 3, "drop_words": [], "keep_words": [],
                "common_cap": 2000},
    "quotes":  {"min_words": 9, "max_words": 26, "count": 1, "look_ahead": 0},
    # `level` is an assumption, not a lookup: neither bundled wordlist carries
    # phrasal verbs, so nothing can confirm or refute it. C1 is kept as the
    # default because a non-compositional phrasal usually is advanced, but it
    # is wrong for the frequent ones — find out, pick up, look up — and it
    # feeds `[cloze] levels`, so at C1 every phrasal also earns a gap card.
    # Lower it when the reader is not served by that.
    "phrasal": {"enabled": True, "min_occurrences": 2, "level": "C1"},
}


def load_config(path):
    try:
        import tomllib
    except ModuleNotFoundError:                      # python < 3.11
        sys.exit("python 3.11+ required (tomllib) — or install tomli and adapt this import")
    with open(path, "rb") as fh:
        cfg = tomllib.load(fh)
    for section, vals in DEFAULTS.items():
        cfg.setdefault(section, {})
        for k, v in vals.items():
            cfg[section].setdefault(k, v)
    base = os.path.dirname(os.path.abspath(path))
    epub = cfg["book"]["epub"]
    cfg["book"]["epub"] = epub if os.path.isabs(epub) else os.path.join(base, epub)
    cfg["_dir"] = base
    return cfg


# ------------------------------------------------------------------ CEFR data
POSMAP = {"noun": "NOUN", "verb": "VERB", "adjective": "ADJ", "adverb": "ADV"}
ORDER = ["A1", "A2", "B1", "B2", "C1", "C2"]


def load_cefr():
    by_pos, any_pos = {}, {}
    for fn in sorted(os.listdir(DATA)):
        if not fn.endswith(".csv"): continue
        with open(os.path.join(DATA, fn), encoding="utf-8-sig") as fh:
            for r in csv.DictReader(fh):
                lvl = (r.get("CEFR") or "").strip()
                if lvl not in ORDER: continue
                for hw in re.split(r"[/,]", r.get("headword", "")):
                    hw = hw.strip().lower()
                    if not hw or " " in hw: continue
                    P = POSMAP.get((r.get("pos") or "").strip().lower())
                    if P: by_pos[(hw, P)] = lvl
                    if hw not in any_pos or ORDER.index(lvl) < ORDER.index(any_pos[hw]):
                        any_pos[hw] = lvl
    return by_pos, any_pos


# ------------------------------------------------------------------- analysis
def analyse(cfg):
    import spacy
    from wordfreq import zipf_frequency

    by_pos, any_pos = load_cefr()
    cap_n = int(cfg["filters"].get("common_cap", 2000))
    try:
        from wordfreq import top_n_list
        common = set(top_n_list("en", cap_n)) if cap_n else set()
    except Exception:
        common = set()
    print(f"CEFR wordlists: {len(by_pos)} pos-tagged entries, {len(any_pos)} headwords",
          file=sys.stderr)

    book = bs.load(cfg["book"]["epub"], cfg)
    units = book.units
    meta = getattr(book, "meta", {}) or {}
    if meta:
        print(f"  epub says: {meta.get('title','?')} — {meta.get('creator','?')}",
              file=sys.stderr)
    total_ch = len(units)
    # Apparatus pages do not get a chapter number, but their prose is still
    # English, so their words count towards the pool unless switched off. A
    # word found only there is flagged rather than dropped.
    matter = book.matter if cfg["source"]["matter_words"] == "count" else []

    nlp = spacy.load("en_core_web_sm", disable=["ner"])
    nlp.max_length = 2_000_000

    counts   = collections.Counter()
    matter_only = collections.Counter()
    posbest  = collections.defaultdict(collections.Counter)
    propn    = collections.Counter()
    chaps    = collections.defaultdict(collections.Counter)
    surface  = collections.Counter()
    upper    = collections.Counter()   # how often a token appears in caps
    phrasal  = collections.Counter()
    ph_chaps = collections.defaultdict(collections.Counter)
    tokens   = 0
    minlen   = cfg["filters"]["min_length"]

    for u in list(units) + list(matter):
        ch, text = (u.index if u.index > 0 else None), u.text
        for w in re.findall(r"[A-Za-z']+", text):
            surface[w.lower()] += 1; tokens += 1
            if w.isupper() and len(w) > 1:
                upper[w.lower()] += 1
        for doc in nlp.pipe([text[i:i + 80_000] for i in range(0, len(text), 80_000)],
                            batch_size=1):
            for t in doc:
                if t.pos_ == "PROPN":
                    propn[t.lemma_.lower()] += 1
                if t.dep_ == "prt" and t.head.pos_ == "VERB":
                    key = f"{t.head.lemma_.lower()} {t.lemma_.lower()}"
                    phrasal[key] += 1
                    if ch is not None:
                        ph_chaps[key][ch] += 1
                if not t.is_alpha or len(t.text) < minlen: continue
                if t.pos_ not in ("NOUN", "VERB", "ADJ", "ADV"): continue
                lem = t.lemma_.lower()
                counts[lem] += 1; posbest[lem][t.pos_] += 1
                if ch is not None:
                    chaps[lem][ch] += 1
                else:
                    matter_only[lem] += 1
        print(f"  {u.label[:40]}: {len(counts)} distinct lemmas so far", file=sys.stderr)

    print(f"{tokens} tokens, {len(counts)} distinct content lemmas", file=sys.stderr)

    drop_words = {w.lower() for w in cfg["filters"]["drop_words"]}
    keep_words = {w.lower() for w in cfg["filters"]["keep_words"]}
    auto_r = float(cfg["filters"]["auto_drop_ratio"])
    rev_r  = float(cfg["filters"]["review_ratio"])
    per_million = tokens / 1e6

    def record(word, pos, n, chlist, is_phrasal=False):
        head = word.split()[0]
        z = zipf_frequency(head, "en")
        modern = 10 ** (z - 3) if z else 0.0
        ratio = (n / per_million / modern) if modern else 9999.0
        # Two wordlists disagree on purpose: CEFR-J levels the everyday sense,
        # Octanove levels a rarer one. Taking the pos-matched entry made drive,
        # cast, rich, wing and echo come out C1 on Conan, because the noun sense
        # is listed there while the verb everyone knows sits at A2 in the other
        # list. The headword is not C1; only the sense is. Cap it at B2 and say
        # why, rather than teaching a beginner word as advanced.
        pos_level = by_pos.get((word, pos))
        low_level = any_pos.get(word)
        # A headword is only as hard as its easiest sense, so when the two lists
        # disagree the easier reading wins. The exception is the one that
        # matters: an everyday headword whose sense here is marked C1/C2. Then
        # the sense is worth a card even though the word is not advanced — lift
        # it to B2 and flag it, rather than teaching "drive" as C1 or "more"
        # as B2.
        rare_sense = bool(pos_level in ("C1", "C2")
                          and (not low_level
                               or ORDER.index(low_level) < ORDER.index("B2"))
                          and (low_level or word in common))
        if pos_level and low_level:
            listed_level = min(pos_level, low_level, key=ORDER.index)
        else:
            listed_level = pos_level or low_level
        if is_phrasal:
            level = cfg["phrasal"]["level"]
        elif rare_sense:
            level = "B2"
        elif listed_level:
            level = listed_level
        else:
            level = ("A2" if z >= 4.6 else "B1" if z >= 4.0 else
                     "B2" if z >= 3.3 else "C1" if z >= 2.4 else "C2" if z else "X")
            # A frequency estimate reads a common word's rare sense as a rare
            # word: drive, cast, rich, wing and echo all landed in C1 on Conan.
            # If the headword is among the most frequent in English, the sense
            # may be worth a card but the word is not C1.
            if word in common and level in ("C1", "C2"):
                level = "B2"
        listed = bool(listed_level)
        flags = []
        if rare_sense:
            flags.append(f"rare-sense (headword is {low_level})")
        if not listed and word in common:
            flags.append("common-word")
        if word in drop_words:
            flags.append("config-drop")
        # a wordlist entry means it is an ordinary English word however the book
        # capitalises it: "Doctor Nelson" must not cost us the noun "doctor"
        if not is_phrasal and not listed and propn[word] >= max(2, n * 0.5):
            flags.append("proper-noun")
        if z == 0 and len(head) >= 4:
            flags.append("not-a-word")
        if ratio >= auto_r:
            flags.append("over-represented")
        elif ratio >= rev_r:
            flags.append("review-ratio")
        if (not is_phrasal and surface[word] == 0
                and (word, pos) not in by_pos):
            flags.append("review-lemma")
        if not chlist and matter_only.get(word):
            flags.append("matter-only")
        # OKR, IED, fMRI arrive lowercased like everything else, so the only
        # trace left is how the surface form was written.
        seen = surface.get(word, 0)
        if (not is_phrasal and len(word) <= 6 and seen
                and upper.get(word, 0) / seen >= 0.6):
            flags.append("acronym")

        # Nothing is ever removed from the pool. These signals only decide how
        # a word arrives in the vetting file: "-" means "we think you do not
        # want this", and the reason is printed on the same line. The user
        # strikes or restores it there, where they can see it.
        sure = {"config-drop", "proper-noun", "not-a-word", "acronym"} & set(flags)
        pair = "over-represented" in flags and len(flags) > 1
        mark = "-" if (bool(sure or pair) and word not in keep_words) else "+"
        return dict(word=word, pos=pos, level=level, n=n, chapters=chlist,
                    first=chlist[0] if chlist else None, zipf=round(z, 2),
                    ratio=round(min(ratio, 9999.0), 1), listed=listed,
                    phrasal=is_phrasal, flags=flags, mark=mark)

    pool = []
    minn = int(cfg["select"]["min_occurrences"])
    levels = set(cfg["select"]["levels"])
    for lem, n in counts.items():
        if n < minn: continue
        pos = posbest[lem].most_common(1)[0][0]
        r = record(lem, pos, n, sorted(chaps[lem]))
        # Everything the book contains stays in the pool, including tokens that
        # are not English words at all. They arrive pre-struck and segregated,
        # never silently absent.
        if r["level"] not in levels and r["mark"] == "+":
            r["mark"] = "-"
            r["flags"].append("out-of-range-level")
        pool.append(r)
    if cfg["phrasal"]["enabled"]:
        pminn = int(cfg["phrasal"]["min_occurrences"])
        for key, n in phrasal.items():
            if n < pminn: continue
            pool.append(record(key, "PHRASAL", n, sorted(ph_chaps[key]), is_phrasal=True))

    pool.sort(key=lambda r: (r["first"] or 999, -r["n"], r["word"]))
    # The book knows its own name; the config is only a preference.
    title = (cfg["book"].get("title") or "").strip()
    if not title or title == "Stranger in a Strange Land":
        title = meta.get("title", "") or title
    return dict(book=title, author=meta.get("creator", ""),
                tokens=tokens, chapters=total_ch,
                method=book.method, notes=book.notes, matter=len(book.matter),
                units=[dict(index=u.index, label=u.label, group=u.group, words=u.words)
                       for u in units],
                pool=pool)


# ---------------------------------------------------------------------- report
def sittings(n_in_range, batch):
    """How many vetting sittings the pool implies. A batch is one sitting."""
    if not n_in_range or batch <= 0:
        return 0
    return -(-n_in_range // batch)     # ceil, without importing math


def report(profile, cfg):
    pool = profile["pool"]
    inrange = [r for r in pool if "out-of-range-level" not in r["flags"]]
    keep = inrange
    demoted = [r for r in inrange if r.get("mark") == "-"]
    rev = [r for r in inrange if r["flags"]]
    by_lvl = collections.Counter(r["level"] for r in keep)
    listed = collections.Counter(r["level"] for r in keep if r["listed"])
    capped = sum(1 for r in keep
                 if any(f.startswith("rare-sense") or f == "common-word"
                        for f in r["flags"]) and r["level"] == "B2")
    L = [f"# {profile['book'] or 'Book'} — vocabulary profile",
         (f"*{profile['author']}*" if profile.get("author") else ""), "",
         f"- {profile['tokens']:,} tokens across {profile['chapters']} units, "
         f"found via **{profile.get('method','?')}**",
         (f"- {profile.get('matter', 0)} apparatus page(s) excluded from the chapter "
          f"count; their words still counted" if profile.get("matter") else ""),
         f"- candidate pool: **{len(inrange)}** words in range "
         f"({len(pool) - len(inrange)} outside `[select] levels`, kept in "
         f"profile.json)",
         f"- vetting: about **{sittings(len(inrange), int(cfg['select'].get('batch', 100)))}** "
         f"sittings at {int(cfg['select'].get('batch', 100))} words each. You mark every "
         f"one of them; no filter knows which words you already have",
         f"- flagged: **{len(rev)}**, of which **{len(demoted)}** arrive pre-struck "
         f"in the vetting file. Nothing is removed", "",
         "## By level", "", "| level | words | confirmed by wordlist |",
         "|---|---:|---:|"]
    for lvl in ORDER:
        if by_lvl[lvl]:
            pct = listed[lvl] / by_lvl[lvl] * 100
            L.append(f"| {lvl} | {by_lvl[lvl]} | {listed[lvl]} ({pct:.0f}%) |")
    ph = [r for r in keep if r["phrasal"]]
    if ph: L.append(f"| phrasal verbs | {len(ph)} | — |")

    L += ["", "A low confirmation rate means the level came from a frequency estimate,",
          "not a dictionary — those words need the closest reading during select.",
          f"{capped} word(s) were capped at B2: the headword is everyday English and "
          "only the sense used here is advanced.", ""]

    for n in profile.get("notes", []):
        L += [f"- structure note: {n}"]
    L += ["", "## New words by unit", "", "| # | unit | new | cumulative |",
          "|---:|---|---:|---:|"]
    labels = {u["index"]: u["label"] for u in profile.get("units", [])}
    first = collections.Counter(r["first"] for r in keep
                                if isinstance(r["first"], int))
    orphan = sum(1 for r in keep if r["first"] is None)
    cum = 0
    for ch in sorted(first):
        cum += first[ch]
        L.append(f"| {ch} | {labels.get(ch, '')} | {first[ch]} | {cum} |")
    if orphan:
        L.append(f"| — | (apparatus pages only) | {orphan} | {cum + orphan} |")

    L += ["", "## Flags", "",
          "Flags never remove a word. They set the mark it arrives with in the "
          "vetting file, so every judgement stays visible and reversible.", ""]
    reasons = collections.Counter(f for r in inrange for f in r["flags"])
    for f, n in reasons.most_common():
        ex = [r["word"] for r in inrange if f in r["flags"]][:12]
        pre = sum(1 for r in inrange if f in r["flags"] and r.get("mark") == "-")
        L.append(f"- **{f}** — {n} ({pre} pre-struck): {', '.join(ex)}")
    L += ["", "`keep_words` forces a word back to `+`; `drop_words` forces it to `-`.", ""]
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="book.toml")
    ap.add_argument("-o", "--out", default=None, help="profile.json path")
    a = ap.parse_args()
    cfg = load_config(a.config)
    prof = analyse(cfg)
    out = a.out or os.path.join(cfg["_dir"], "profile.json")
    json.dump(prof, open(out, "w", encoding="utf-8"), ensure_ascii=False)
    md = os.path.splitext(out)[0] + ".md"
    open(md, "w", encoding="utf-8").write(report(prof, cfg))
    inrange = [r for r in prof["pool"] if "out-of-range-level" not in r["flags"]]
    pre = sum(1 for r in inrange if r.get("mark") == "-")
    batch = int(cfg["select"].get("batch", 100))
    print(f"{len(inrange)} candidates in range ({pre} arrive pre-struck) -> {out}\n"
          f"  about {sittings(len(inrange), batch)} vetting sitting(s) at {batch} words\n"
          f"report -> {md}", file=sys.stderr)


if __name__ == "__main__":
    main()
