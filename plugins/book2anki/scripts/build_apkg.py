#!/usr/bin/env python3
"""
build_apkg.py — the note type, the CSS, the two card templates, and the writer.

A library: build_deck.py calls `build(cards, out, ...)`. There is no command
line here on purpose, since card data lives in python modules rather than in a
table.

Needs genanki.
"""
import re, genanki

# genanki writes every card to the note's deck and ignores a template's deck
# override, so route each card by its own deck_id when one is set.
_write = genanki.Card.write_to_db
def _write_routed(self, cursor, timestamp, deck_id, note_id, id_gen, due=0):
    return _write(self, cursor, timestamp, getattr(self, "deck_id", None) or deck_id,
                  note_id, id_gen, due)
genanki.Card.write_to_db = _write_routed

FIELDS = ["Word","POS_IPA","Definition_EN","Translation_RU",
          "Book_Sentence","Book_Sentence_2","Book_Ref",
          "Examples","Collocations","Word_Family",
          "Synonyms","Antonyms","False_Friends","Register","Register_Verdict",
          "Stat_First","Stat_Freq","Cloze_On","Cloze_Front","Cloze_Source","Level"]

CSS = """
.card{font-family:-apple-system,"Segoe UI",Roboto,sans-serif;font-size:17px;
 line-height:1.55;text-align:left;color:#1c1c1e;background:#fdfdfb;padding:14px}
.nightMode .card{color:#e6e6e6;background:#1b1b1d}
.word{font-size:34px;font-weight:650;letter-spacing:-.02em;margin-bottom:2px}
.pos{font-size:14px;color:#8a8a8e;margin-bottom:0}
.lvl,.vd{display:inline-block;font-size:11px;font-weight:700;letter-spacing:.09em;
 padding:2px 8px;border-radius:10px;vertical-align:3px;margin-left:9px}
.lvl{background:#e8e4d9;color:#5b5546}
.nightMode .lvl{background:#3a362c;color:#cfc7b3}
.vd{background:#e4ecdf;color:#3f6b4f}
.vd.care{background:#f4ead6;color:#8a6a2a}
.vd.recog{background:#f2e0e0;color:#8a4a4a}
.nightMode .vd{background:#2b3a2f;color:#8fc9a3}
.nightMode .vd.care{background:#3d3524;color:#d8b06a}
.nightMode .vd.recog{background:#3a2a2a;color:#d99494}
hr{border:0;border-top:1px solid #e2e0d8;margin:15px 0}
.nightMode hr{border-top:1px solid #34343a}
.def{font-size:18px;margin-bottom:8px}
.def .sense{display:flex;gap:9px;margin:0 0 7px}
.def .sense:last-child{margin-bottom:0}
.def .sn{flex:0 0 auto;color:#a8a49a;font-variant-numeric:tabular-nums}
.nightMode .def .sn{color:#6e6a62}
.ru{font-size:18px;color:#9a6b3f;font-weight:550;margin-bottom:4px}
.nightMode .ru{color:#d8a066}
.lab{font-size:11px;font-weight:700;letter-spacing:.11em;text-transform:uppercase;
 color:#a8a49a;margin:17px 0 6px}
.book{border-left:3px solid #c9a227;padding:2px 0 2px 12px;font-style:italic;color:#4a4a4f}
.nightMode .book{color:#c9c9cf}
.book p{margin:0 0 9px}
.book p:last-of-type{margin-bottom:0}
.ref{font-size:13px;color:#8a8a8e;font-style:normal;margin-top:8px}
ul.ex{margin:0;padding-left:19px}
ul.ex li{margin:5px 0;padding-left:3px}
ul.ex li::marker{color:#c0bcb0;font-size:13px}
.nightMode ul.ex li::marker{color:#5c5850}
.col,.fam{font-size:15px;color:#6b6b70}
.nightMode .col,.nightMode .fam{color:#a9a9b0}
.syn{font-size:15px;color:#3f6b4f}
.nightMode .syn{color:#7fbf95}
.ant{font-size:15px;color:#8a4a4a}
.nightMode .ant{color:#d08a8a}
.ff{font-size:15px;color:#7a6030}
.nightMode .ff{color:#c9a55e}
.reg{font-size:15px;color:#6b6b70;background:#f4f2ec;border-radius:8px;padding:9px 11px}
.nightMode .reg{color:#a9a9b0;background:#24242a}
.strow{display:flex;gap:10px;font-size:14px;margin:0 0 5px}
.strow:last-child{margin-bottom:0}
.slab{flex:0 0 8.6em;color:#a8a49a;font-size:11px;font-weight:700;letter-spacing:.09em;
 text-transform:uppercase;padding-top:2px}
.nightMode .slab{color:#6e6a62}
.sval{color:#6b6b70;font-variant-numeric:tabular-nums}
.nightMode .sval{color:#a9a9b0}
b{color:#8a6d1f}.nightMode b{color:#e0b84a}
details.more{margin-top:17px;border-top:1px solid #e2e0d8;padding-top:2px}
.nightMode details.more{border-top:1px solid #34343a}
details.more>summary{list-style:none;cursor:pointer;padding:9px 0 1px;
 font-size:11px;font-weight:700;letter-spacing:.09em;text-transform:uppercase;color:#a8a49a}
details.more>summary::-webkit-details-marker{display:none}
details.more>summary::after{content:" +";font-weight:700}
details.more[open]>summary::after{content:" \2212"}
details.more>summary:hover{color:#7a766c}
details.more>*:first-of-type+.lab{margin-top:11px}
.gap{font-size:19px;line-height:1.6;font-style:italic;border-left:3px solid #c9a227;
 padding:2px 0 2px 12px;color:#3a3a3f}
.nightMode .gap{color:#dcdce2}
.blank{font-style:normal;font-weight:700;letter-spacing:.06em;color:#8a6d1f}
.nightMode .blank{color:#e0b84a}
.hint{margin-top:13px;font-size:15px;color:#9a6b3f;opacity:.75}
.nightMode .hint{color:#d8a066}
.src{font-size:12px;color:#a8a49a;margin-top:9px}
"""

FRONT = '<div class="word">{{Word}}</div>'
BACK = """{{FrontSide}}<hr>
<div class="pos">{{POS_IPA}}<span class="lvl">{{Level}}</span>{{Register_Verdict}}</div>
<div class="lab">description</div><div class="def">{{Definition_EN}}</div>
<div class="lab">translation</div><div class="ru">{{Translation_RU}}</div>
{{#Book_Sentence}}<div class="lab">from the book</div>
<div class="book"><p>{{Book_Sentence}}</p>{{#Book_Sentence_2}}<p>{{Book_Sentence_2}}</p>{{/Book_Sentence_2}}
<div class="ref">{{Book_Ref}}</div></div>{{/Book_Sentence}}
<div class="lab">in the wild</div>{{Examples}}
{{#Collocations}}<div class="lab">collocations</div><div class="col">{{Collocations}}</div>{{/Collocations}}
{{#Word_Family}}<div class="lab">word family</div><div class="fam">{{Word_Family}}</div>{{/Word_Family}}
{{#Synonyms}}<div class="lab">synonyms</div><div class="syn">{{Synonyms}}</div>{{/Synonyms}}
{{#Antonyms}}<div class="lab">antonyms</div><div class="ant">{{Antonyms}}</div>{{/Antonyms}}
{{#False_Friends}}<div class="lab">false friends</div><div class="ff">{{False_Friends}}</div>{{/False_Friends}}
{{#Register}}<div class="lab">register</div><div class="reg">{{Register}}</div>{{/Register}}
{{#Stat_First}}<div class="lab">statistics</div>
<div class="strow"><span class="slab">first appearance</span><span class="sval">{{Stat_First}}</span></div>
{{#Stat_Freq}}<div class="strow"><span class="slab">frequency</span><span class="sval">{{Stat_Freq}}</span></div>{{/Stat_Freq}}{{/Stat_First}}
"""

TAIL_LABS = ["collocations","word family","synonyms","antonyms",
             "false friends","register","statistics"]

def fold(back):
    """Wrap everything from the collocations block down in a <details>."""
    i = back.find('{{#Collocations}}')
    if i < 0: return back
    return (back[:i] + '<details class="more"><summary>details</summary>\n'
            + back[i:] + "</details>\n")

CLOZE_FRONT = """{{#Cloze_On}}{{#Cloze_Front}}<div class="lab">fill the gap</div>
<div class="gap">{{Cloze_Front}}</div>
<div class="hint">{{Translation_RU}}</div>{{/Cloze_Front}}{{/Cloze_On}}"""

CLOZE_BACK = """<div class="lab">fill the gap</div>
<div class="gap">{{Book_Sentence}}{{^Book_Sentence}}{{Cloze_Source}}{{/Book_Sentence}}</div>
<div class="src">{{Cloze_Source}}</div>
<hr><div class="word">{{Word}}</div>
<div class="pos">{{POS_IPA}}<span class="lvl">{{Level}}</span>{{Register_Verdict}}</div>
<div class="def">{{Definition_EN}}</div>
<div class="ru">{{Translation_RU}}</div>"""

def bullets(raw):
    """Plain lines in the table -> <ul> markup on the card."""
    items = [x.strip() for x in re.split(r"<br\s*/?>|\n", raw or "") if x.strip()]
    if not items: return ""
    return '<ul class="ex">' + "".join(f"<li>{x}</li>" for x in items) + "</ul>"

def senses(text):
    """'(1) foo (2) bar' -> a numbered list, one sense per line. Single-sense text
    passes through untouched."""
    parts = re.split(r"\((\d+)\)\s*", text or "")
    if len(parts) < 3:
        return text or ""
    lead, rest = parts[0].strip(), parts[1:]
    out = [f'<div style="margin-bottom:7px">{lead}</div>'] if lead else []
    for num, body in zip(rest[0::2], rest[1::2]):
        body = body.strip()
        if body:
            out.append(f'<div class="sense"><span class="sn">{num} \u2013</span>'
                       f'<span>{body}</span></div>')
    return "".join(out)

INFL = re.compile(r"<b>(.+?)</b>", re.S)

def gap(sentence, word):
    """Blank out the marked form: keeps the first letter, matches the length."""
    m = INFL.search(sentence or "")
    if not m: return ""
    def blank(tok):
        return tok[0] + "_" * max(len(tok) - 1, 2)
    hidden = " ".join(blank(t) if i == 0 else "_" * max(len(t), 2)
                      for i, t in enumerate(m.group(1).split()))
    return (sentence[:m.start()] + f'<span class="blank">{hidden}</span>'
            + sentence[m.end():])

def first_example(raw):
    items = [x.strip() for x in re.split(r"<br\s*/?>|\n", raw or "") if x.strip()]
    return items[0] if items else ""

def _forms(word):
    """Inflected surface forms; reuses fill_quotes.py when it sits alongside."""
    try:
        import importlib.util, os, sys
        sp = importlib.util.spec_from_file_location(
            "fq", os.path.join(os.path.dirname(os.path.abspath(__file__)), "fill_quotes.py"))
        fq = importlib.util.module_from_spec(sp); sys.modules.setdefault("fq", fq)
        sp.loader.exec_module(fq)
        return fq.forms(word)
    except Exception:
        w = word.lower()
        return sorted({w, w + "s", w + "es", w + "ed", w + "ing"}, key=len, reverse=True)

def mark(sentence, word):
    """Wrap the first inflected form of `word` found in a plain sentence in <b>."""
    for f in _forms(word):
        m = re.search(r"\b" + re.escape(f) + r"\b", sentence or "", re.I)
        if m:
            return sentence[:m.start()] + "<b>" + m.group(0) + "</b>" + sentence[m.end():]
    return ""

def verdict(register):
    """Leading verdict of the Register field -> a coloured chip next to the level."""
    # writing-standards.md asks for " \u2014 ", but three independent writers on one
    # book produced a mix of that, " -- " and " - ", and the penalty for the
    # plain hyphen was silent: no split, so the whole sentence became the key,
    # the lookup missed and 57 of 92 cards lost their chip. The verdict words
    # are still what is checked; only the dash is forgiven.
    head = re.split(r"\s+[\u2013\u2014-]+\s+", (register or "").strip(), maxsplit=1)[0]
    key = head.lower().rstrip(".")
    cls = {"safe to use": "", "use with care": " care",
           "recognition only": " recog", "mixed": " care"}.get(key)
    return "" if cls is None else f'<span class="vd{cls}">{key}</span>'

def stable_id(text, base=1738490000):
    """Deterministic per-book model/deck ids so rebuilds keep hitting the same deck."""
    import hashlib
    return base + int(hashlib.sha256(text.encode("utf-8")).hexdigest()[:8], 16) % 9_000_000


def build(rows, out, deck="Vocabulary", gap_deck="::Gap",
          flat=False, no_cloze=False, tag_prefix="book", model_name=None):
    """Render card dicts straight into an .apkg. Returns the note count."""
    gap_name = (deck + gap_deck) if gap_deck.startswith("::") else gap_deck
    model_id = stable_id("model:" + tag_prefix)
    deck_id  = stable_id("deck:" + deck)
    gap_id   = stable_id("gap:" + (gap_name or deck))
    back = BACK if flat else fold(BACK)
    tmpl = [{"name": "EN -> meaning", "qfmt": FRONT, "afmt": back}]
    if not no_cloze:
        t = {"name": "gap in context", "qfmt": CLOZE_FRONT, "afmt": CLOZE_BACK}
        if gap_name: t["did"] = gap_id
        tmpl.append(t)
    model = genanki.Model(model_id, model_name or f"{tag_prefix} vocab",
                          fields=[{"name": f} for f in FIELDS], templates=tmpl, css=CSS)
    main_deck = genanki.Deck(deck_id, deck)
    decks = [main_deck]
    if gap_name and not no_cloze:
        decks.append(genanki.Deck(gap_id, gap_name))

    n = g = 0
    for r in rows:
        src = (r.get("Book_Sentence") or "").strip()
        if not src or src == "[[auto]]" or "<b>" not in src:
            src = mark(first_example(r.get("Examples")), r.get("Word", ""))
        cf = gap(src, r.get("Word", "")) if r.get("Cloze_On") else ""
        vals = []
        for f in FIELDS:
            if   f == "Register_Verdict": vals.append(verdict(r.get("Register")))
            elif f == "Examples":         vals.append(bullets(r.get(f) or ""))
            elif f == "Definition_EN":    vals.append(senses(r.get(f) or ""))
            elif f == "Cloze_Front":      vals.append(cf)
            elif f == "Cloze_Source":     vals.append(src if cf else "")
            else:                         vals.append(r.get(f) or "")
        note = genanki.Note(model=model, fields=vals, tags=(r.get("Tags") or "").split())
        # identity is the word, not the field contents: editing a card later must
        # update the existing note rather than create a duplicate and lose its history
        note.guid = genanki.guid_for(tag_prefix, r["Word"].strip().lower())
        if gap_name and not no_cloze:
            for c in note.cards:
                if c.ord == 1: c.deck_id = gap_id
        main_deck.add_note(note); n += 1
        g += any(c.ord == 1 for c in note.cards)
    genanki.Package(decks).write_to_file(out)
    where = (f" ({g} gap cards -> {gap_name})" if gap_name and not no_cloze
             else (f" ({g} gap cards in the main deck)" if not no_cloze else ""))
    print(f"{n} notes -> {out}{where}", file=__import__("sys").stderr)
    return n
