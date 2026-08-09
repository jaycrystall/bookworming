#!/usr/bin/env python3
"""
preview.py — HTML previews of the deck. Library only; build_deck.py drives it.

Two pages are produced:
  * the recognition cards (one card back each)
  * the gap cards (front and back side by side, one row per word)
"""
import os, sys, importlib.util

_HERE = os.path.dirname(os.path.abspath(__file__))
_sp = importlib.util.spec_from_file_location("b", os.path.join(_HERE, "build_apkg.py"))
b = importlib.util.module_from_spec(_sp); sys.modules.setdefault("b", b)
try: _sp.loader.exec_module(b)
except SystemExit: pass

PAGE = """<!doctype html><meta charset="utf-8"><title>%(title)s</title>
<style>
body{margin:0;background:#0f0f11;padding:22px;font-family:-apple-system,"Segoe UI",Roboto,sans-serif}
h1{color:#e6e6e6;font-size:15px;font-weight:600;letter-spacing:.01em;margin:0 0 4px}
h1 span{color:#6e6a62;font-weight:400}
.sub{color:#6e6a62;font-size:12px;margin:0 0 22px}
.grid{display:flex;flex-wrap:wrap;gap:18px;align-items:flex-start}
.rows{display:flex;flex-direction:column;gap:26px}
.pair{display:flex;flex-wrap:wrap;gap:14px;align-items:flex-start}
.pairtag{width:100%%;color:#6e6a62;font-size:10px;font-weight:700;letter-spacing:.12em;
 text-transform:uppercase}
.card{width:min(430px,94vw);border-radius:14px;box-shadow:0 2px 18px #0008}
.cardtag{font-size:10px;font-weight:700;letter-spacing:.12em;text-transform:uppercase;
 color:#6e6a62;margin-bottom:12px}
%(css)s</style>
<h1>%(h1)s <span>%(hsub)s</span></h1><div class="sub">%(sub)s</div>
<div class="%(wrap)s">%(body)s</div>"""

TAIL = (("collocations","Collocations","col"), ("word family","Word_Family","fam"),
        ("synonyms","Synonyms","syn"), ("antonyms","Antonyms","ant"),
        ("false friends","False_Friends","ff"),
        ("register","Register","reg"))

def clean(v):
    v = (v or "").strip()
    return "" if v == "[[auto]]" else v

def _head(r):
    return (f'<div class="pos">{r["POS_IPA"]}<span class="lvl">{r["Level"]}</span>'
            f'{b.verdict(r.get("Register"))}</div>')

# ------------------------------------------------------------- recognition card
def main_card(r, flat=False):
    q1, q2 = clean(r.get("Book_Sentence")), clean(r.get("Book_Sentence_2"))
    p = [f'<div class="word">{r["Word"]}</div><hr>', _head(r),
         '<div class="lab">description</div>',
         f'<div class="def">{b.senses(r["Definition_EN"])}</div>',
         '<div class="lab">translation</div>',
         f'<div class="ru">{r["Translation_RU"]}</div>']
    if q1 or q2 or r.get("Book_Ref"):
        body = "".join(f"<p>{q}</p>" for q in (q1, q2) if q)
        p.append(f'<div class="lab">from the book</div><div class="book">{body}'
                 f'<div class="ref">{r.get("Book_Ref", "")}</div></div>')
    p.append(f'<div class="lab">in the wild</div>{b.bullets(r["Examples"])}')

    tail = []
    for lab, key, cls in TAIL:
        if r.get(key):
            tail.append(f'<div class="lab">{lab}</div><div class="{cls}">{r[key]}</div>')
    first, freq = clean(r.get("Stat_First")), clean(r.get("Stat_Freq"))
    if first or freq:
        tail.append('<div class="lab">statistics</div>')
        for slab, val in (("first appearance", first), ("frequency", freq)):
            if val:
                tail.append(f'<div class="strow"><span class="slab">{slab}</span>'
                            f'<span class="sval">{val}</span></div>')
    if tail:
        p.append("".join(tail) if flat else
                 '<details class="more"><summary>details</summary>' + "".join(tail) + "</details>")
    return '<div class="card">' + "".join(p) + "</div>"

# --------------------------------------------------------------------- gap card
def _gap_source(r):
    src = clean(r.get("Book_Sentence"))
    if src and "<b>" in src:
        return src, "from the book"
    return b.mark(b.first_example(r.get("Examples")), r.get("Word", "")), "example sentence"

def gap_pair(r):
    src, label = _gap_source(r)
    front = b.gap(src, r.get("Word", ""))
    if not front: return ""
    f = ('<div class="card"><div class="cardtag">front</div>'
         '<div class="lab">fill the gap</div>'
         f'<div class="gap">{front}</div>'
         f'<div class="hint">{r["Translation_RU"]}</div></div>')
    back = ('<div class="card"><div class="cardtag">back</div>'
            '<div class="lab">fill the gap</div>'
            f'<div class="gap">{src}</div><div class="src">{label}</div>'
            f'<hr><div class="word">{r["Word"]}</div>{_head(r)}'
            f'<div class="def">{b.senses(r["Definition_EN"])}</div>'
            f'<div class="ru">{r["Translation_RU"]}</div></div>')
    tag = f'<div class="pairtag">{r["Word"]} &middot; {r["Level"]} &middot; {label}</div>'
    return f'<div class="pair">{tag}{f}{back}</div>'

# ----------------------------------------------------------------------- output
def _render(path, title, h1, hsub, sub, wrap, body):
    open(path, "w", encoding="utf-8").write(PAGE % {
        "title": title, "h1": h1, "hsub": hsub, "sub": sub,
        "wrap": wrap, "css": b.CSS.replace(".nightMode ", ""), "body": body})

def write(rows, out, flat=False, gap_out=None, deck="Stranger in a Strange Land"):
    """Write the recognition preview to `out` and the gap preview beside it."""
    if gap_out is None:
        stem, ext = os.path.splitext(out)
        gap_out = f"{stem}.gap{ext or '.html'}"

    main = [main_card(r, flat) for r in rows]
    _render(out, "SiaSL - recognition cards", deck, "&mdash; recognition cards",
            f"{len(main)} cards &middot; card backs, DETAILS collapsed as in Anki",
            "grid", "".join(main))

    gaps = [g for g in (gap_pair(r) for r in rows if r.get("Cloze_On")) if g]
    _render(gap_out, "SiaSL - gap cards", deck + "::Gap", "&mdash; gap in context",
            f"{len(gaps)} cards &middot; front and back, C1 and sense traps only",
            "rows", "".join(gaps))

    print(f"{len(main)} recognition -> {out}", file=sys.stderr)
    print(f"{len(gaps)} gap -> {gap_out}", file=sys.stderr)
    return len(main), len(gaps)
