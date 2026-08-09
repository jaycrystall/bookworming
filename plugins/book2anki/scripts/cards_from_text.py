#!/usr/bin/env python3
"""
cards_from_text.py — turn a compact slice file into a card module.

    python3 cards_from_text.py gen/ch12/slice-03.txt \
            --profile profile.json -o cards/ch12/slice-03.py

Why a text format rather than python written directly: writing a python literal
spends about a sixth of every card on `dict(`, field names, quotes and escaping,
and it makes the writer responsible for escaping Russian strings — which is how
stray characters and broken quotes get in. Here the writer emits data and this
script emits code.

It also removes a whole class of divergence. `Word`, `Level`, part of speech,
IPA and the chapter tag are not in the format at all: they are joined in from
`profile.json`, so the writer cannot restate them differently from the profile.

Format — one block per card, blocks separated by a blank line:

    = fret
    def To worry continuously about small things, turning the worry over in your
        mind instead of acting on it.
    ru  беспокоиться по мелочам, изводить себя, дёргаться
    ref Ch. 12 — the dated transitive 'don't let it fret you' appears later.
    ex  Stop fretting about the code review — it will land tomorrow.
    ex  She fretted over every comma in the contract for a week.
    ex  Don't let the raw numbers fret you; the trend is what matters.
    col fret about / over sth · quit fretting · don't let it fret you (dated)
    fam fretful (adj — restless and complaining, most often of a baby) · fretfully
    syn worry · fuss · stew (informal) · agonize (stronger) · brood (darker)
    ant relax · rest easy · take it in one's stride · shrug sth off
    ff  A fret is also the metal ridge on a guitar neck.
    reg Mixed — the intransitive verb is safe, the transitive is recognition only.

`=` opens a card. `ex` repeats. A line indented by whitespace continues the
previous tag. `ref`, `ff` and `fam` may be omitted. Everything else is required.

Stdlib only.
"""
# Drop this dir from sys.path so it can't shadow stdlib. See build_deck.py.
import os as _os, sys as _sys
_HERE = _os.path.realpath(_os.path.dirname(__file__))
_sys.path[:] = [p for p in _sys.path
                if _os.path.realpath(p or _os.getcwd()) != _HERE]
del _os, _sys, _HERE

import argparse, importlib.util, json, os, re, sys, unicodedata

_HERE = os.path.dirname(os.path.abspath(__file__))

TAGS = {
    "def": "Definition_EN", "ru": "Translation_RU", "ref": "Book_Ref",
    "col": "Collocations", "fam": "Word_Family", "syn": "Synonyms",
    "ant": "Antonyms", "ff": "False_Friends", "reg": "Register",
}
REPEATED = {"ex": "Examples"}
REQUIRED = ("Definition_EN", "Translation_RU", "Examples", "Register")
VERDICTS = ("safe to use", "use with care", "recognition only", "mixed")

# A field is either English-with-punctuation or Russian-with-punctuation. Any
# other script is generative debris — it happened once, in a 30k-token reply,
# and it is not something a human reviewer will reliably catch.
ALLOWED_SCRIPTS = {"LATIN", "CYRILLIC", "COMMON", "INHERITED"}
IPA_EXTRA = set("ˈˌːəɑæʌɔɜɪʊŋʃʒθðtʃdʒɡ")


def foreign_chars(text):
    bad = set()
    for ch in text or "":
        if ch in IPA_EXTRA or ch.isspace():
            continue
        try:
            name = unicodedata.name(ch).split()[0]
        except ValueError:
            continue
        if name not in ALLOWED_SCRIPTS and not unicodedata.category(ch).startswith(("P", "S", "N", "Z")):
            bad.add(ch)
    return "".join(sorted(bad))


def parse(path):
    """-> (cards, errors). A card is a dict of card-spec field names."""
    cards, errors = [], []
    cur, tag = None, None
    for lineno, raw in enumerate(open(path, encoding="utf-8"), 1):
        line = raw.rstrip("\n")
        if not line.strip():
            tag = None
            continue
        if line.lstrip().startswith("#"):
            continue

        if line.startswith("="):
            if cur:
                cards.append(cur)
            cur = {"Word": line[1:].strip(), "_line": lineno, "Examples": []}
            tag = None
            continue

        if line[0].isspace():                        # continuation
            if cur is None or tag is None:
                errors.append(f"{path}:{lineno}: continuation with no tag")
                continue
            key = REPEATED.get(tag) or TAGS.get(tag)
            if key in ("Examples",):
                cur["Examples"][-1] += " " + line.strip()
            else:
                cur[key] = (cur.get(key, "") + " " + line.strip()).strip()
            continue

        m = re.match(r"([a-z]{2,3})\s+(.*)$", line)
        if not m:
            errors.append(f"{path}:{lineno}: cannot read {line[:40]!r}")
            continue
        tag, value = m.group(1), m.group(2).strip()
        if cur is None:
            errors.append(f"{path}:{lineno}: {tag} before any '=' headword")
            continue
        if tag in REPEATED:
            cur["Examples"].append(value)
        elif tag in TAGS:
            if TAGS[tag] in cur:
                errors.append(f"{path}:{lineno}: {tag} given twice for {cur['Word']!r}")
            cur[TAGS[tag]] = value
        else:
            errors.append(f"{path}:{lineno}: unknown tag {tag!r} "
                          f"(known: {', '.join(sorted(set(TAGS) | set(REPEATED)))})")
    if cur:
        cards.append(cur)
    return cards, errors


def join_profile(cards, profile_path, ipa_mod):
    """Fill in everything the profile already knows, so the writer cannot restate it."""
    prof = json.load(open(profile_path, encoding="utf-8"))
    pool = {r["word"]: r for r in prof["pool"]}
    errors = []
    for c in cards:
        r = pool.get(c["Word"].lower())
        if r is None:
            errors.append(f"{c['Word']!r} (line {c['_line']}) is not in the profile pool")
            continue
        c["Level"] = r["level"]
        c["POS_IPA"] = ipa_mod.pos_ipa(r["word"], r["pos"])
        tags = [f"cefr::{r['level'].lower()}",
                f"pos::{ipa_mod.POS_WORD.get(r['pos'], r['pos'].lower()).replace(' ', '-')}"]
        tags += [f"flag::{f.split()[0].replace('(', '')}" for f in r.get("flags", [])
                 if f.startswith("rare-sense")]
        c["Tags"] = " ".join(tags)
    return errors


def lint(cards):
    errors = []
    for c in cards:
        w = c.get("Word", "?")
        for f in REQUIRED:
            if not (c.get(f) or ""):
                errors.append(f"{w}: missing {f}")
        ex = [x for x in c.get("Examples", []) if x.strip()]
        if len(ex) < 3:
            errors.append(f"{w}: {len(ex)} examples, expected 3")
        reg = (c.get("Register") or "").strip().lower()
        if reg and not any(reg.startswith(v) for v in VERDICTS):
            errors.append(f"{w}: register must open with one of {', '.join(VERDICTS)}")
        for f in ("Definition_EN", "Translation_RU", "Register", "Collocations",
                  "Word_Family", "Synonyms", "Antonyms", "False_Friends", "Book_Ref"):
            bad = foreign_chars(c.get(f, ""))
            if bad:
                errors.append(f"{w}: {f} contains {bad!r} — not Latin or Cyrillic")
        for f in ("Book_Sentence", "Book_Sentence_2", "Stat_First", "Stat_Freq"):
            if c.get(f):
                errors.append(f"{w}: {f} is computed at build time, do not write it")
    return errors


def emit(cards, out_path, source):
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    order = ["Word", "POS_IPA", "Level", "Definition_EN", "Translation_RU",
             "Book_Ref", "Examples", "Collocations", "Word_Family",
             "Synonyms", "Antonyms", "False_Friends", "Register", "Tags"]
    L = ["# -*- coding: utf-8 -*-",
         f'"""Generated from {os.path.basename(source)} by cards_from_text.py.',
         "",
         "Do not edit here — edit the slice file and regenerate, or the two drift.",
         '"""', "", "CARDS = ["]
    for c in cards:
        L.append("dict(")
        for f in order:
            v = c.get(f)
            if not v:
                continue
            if f == "Examples":
                L.append("  Examples=[")
                for x in v:
                    L.append(f"    {x!r},")
                L.append("  ],")
            else:
                L.append(f"  {f}={v!r},")
        L.append("),")
    L.append("]")
    open(out_path, "w", encoding="utf-8").write("\n".join(L) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("slice", help="the compact slice file")
    ap.add_argument("--profile", default="profile.json")
    ap.add_argument("-o", "--out", required=True)
    a = ap.parse_args()

    sp = importlib.util.spec_from_file_location("ipa", os.path.join(_HERE, "ipa.py"))
    ipa_mod = importlib.util.module_from_spec(sp)
    sys.modules.setdefault("ipa", ipa_mod)
    sp.loader.exec_module(ipa_mod)

    cards, errors = parse(a.slice)
    errors += join_profile(cards, a.profile, ipa_mod)
    errors += lint(cards)
    for e in errors:
        print(f"  {e}", file=sys.stderr)
    if errors:
        sys.exit(f"{len(errors)} problem(s); nothing written")
    for c in cards:
        c.pop("_line", None)
    emit(cards, a.out, a.slice)
    print(f"{len(cards)} cards -> {a.out}", file=sys.stderr)


if __name__ == "__main__":
    main()
