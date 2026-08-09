#!/usr/bin/env python3
"""
book_source.py — turn a book file into a list of units (chapters), without
assuming anything about how that book names or lays out its chapters.

    from book_source import load
    book = load("book.epub", cfg)
    for u in book.units:
        print(u.index, u.label, len(u.text.split()))

Books disagree about almost everything. Chapters may be called "Chapter 12",
"XII", "Twelve", "Глава 3", "The Gift of the Magi", or nothing at all. Some
books number from one, some restart inside each part. Many EPUBs from
conversion services carry a table of contents that is empty, truncated, or
lists only the title. So nothing here matches on the word "chapter", and
nothing depends on a number being present in the heading text.

Instead the loader tries a cascade of increasingly weak signals and reports
which one it used, so the caller can tell the user how much to trust the
chapter data:

    headings   heading tags in the markup, at whichever level actually marks
               chapters. Structural, language-independent, works on named
               chapters. Usually the best signal, and often better than the
               book's own table of contents.
    toc        the declared table of contents (EPUB3 nav or EPUB2 NCX), used
               when it is present and not degenerate.
    spine      one document per unit. Coarse, but many EPUBs are laid out with
               one chapter per file.
    pattern    a regex supplied by the user in book.toml, for books whose
               structure lives only in the text.
    single     the whole book as one unit. Everything still builds; only the
               per-chapter statistics lose their meaning.

Stdlib only.
"""
# Drop this dir from sys.path so it can't shadow stdlib. See build_deck.py.
import os as _os, sys as _sys
_HERE = _os.path.realpath(_os.path.dirname(__file__))
_sys.path[:] = [p for p in _sys.path
                if _os.path.realpath(p or _os.getcwd()) != _HERE]
del _os, _sys, _HERE

import collections, math, os, re, statistics, sys, zipfile
from html.parser import HTMLParser

__all__ = ["Unit", "Book", "load", "close_calls", "epub_meta"]

HEADING_TAGS = ("h1", "h2", "h3", "h4")

# Badly converted EPUBs wrap ordinary paragraphs in heading tags. A heading is
# short, and it does not end a sentence — that holds in any language, which is
# why the test is shape rather than vocabulary.
HEADING_MAX_WORDS = 12
HEADING_MAX_CHARS = 80


_QUOTES = "\"\u201c\u201d\u00ab\u00bb"
_DANGLING = ".?!\u2026-\u2013\u2014,;"


def looks_like_heading(text):
    t = (text or "").strip()
    if not t:
        return False
    if len(t) > HEADING_MAX_CHARS or len(t.split()) > HEADING_MAX_WORDS:
        return False
    if any(q in t for q in _QUOTES):
        return False                                  # dialogue, not a heading
    if t[0] in "-\u2013\u2014\u2022*\u00b7":
        return False                                  # a blurb attribution or a bullet
    if re.search(r"[.!?\u2026]\s+\S", t):
        return False                                  # more than one sentence
    core = t.rstrip(" \u2019')]\u00bb")
    return bool(core) and core[-1] not in _DANGLING


# Apparatus pages: not part of the book you are reading, and they must not
# take up a chapter number. Matched loosely and only as a prefix of the label.
# Standard book apparatus. Deliberately generic: no publisher names, no
# watermarks, no marketing-blurb wording. Those are properties of one shop's
# files, not of books, and a list of them would only ever be as long as the
# sample it was written from. Anything not caught by name is caught by being a
# short scrap at the very front or back.
MATTER_TERMS = (
    "contents", "table of contents", "copyright", "acknowledg", "dedication",
    "about the author", "about the publisher", "about the translator",
    "also by", "by the same author", "other books", "index", "colophon",
    "title page", "half title", "cover", "imprint", "front matter",
    "back matter", "credits", "permissions", "bibliograph", "further reading",
    "author's note", "translator's note", "endnotes", "footnotes", "notes",
    "references", "foreword", "preface", "epigraph", "errata", "list of figures",
    "list of tables", "glossary of", "praise",
)


def _norm(s):
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


def looks_like_matter(label, words, position, total, min_words, title=None):
    lab = (label or "").strip().lower().lstrip("#*- ")
    if any(lab.startswith(t) for t in MATTER_TERMS):
        return True
    # a unit called exactly what the book is called is its title page
    if title and position <= 3 and _norm(lab) == _norm(title):
        return True
    # a bare filename is never a chapter name
    if re.fullmatch(r"[\w.\-]+\.x?html?", lab or ""):
        return words < min_words
    # unlabelled scraps at the very front or back of the file
    edge = position <= 2 or position > total - 2
    return edge and words < min_words


class Unit:
    """One chapter-sized piece of the book. `index` is 1-based reading order."""
    __slots__ = ("index", "label", "text", "group")

    def __init__(self, index, label, text, group=None):
        self.index, self.label, self.text, self.group = index, label, text, group

    @property
    def words(self):
        return len(self.text.split())

    def __repr__(self):
        return f"Unit({self.index}, {self.label!r}, {self.words}w)"


class Book:
    def __init__(self, units, method, notes=None, matter=None, scores=None):
        self.units = units                   # the chapters, renumbered 1..n
        self.matter = matter or []           # apparatus pages, kept out of the count
        self.method = method                 # how the units were found
        self.notes = notes or []
        self.scores = scores or []           # every candidate considered
        self.meta = {}                       # dc:title / dc:creator from the epub

    @property
    def all_text(self):
        """Chapters plus apparatus — for vocabulary counting, not for numbering."""
        return self.units + self.matter

    def __len__(self):
        return len(self.units)

    @property
    def summary(self):
        if not self.units:
            return "no text found"
        w = [u.words for u in self.units]
        return (f"{len(self.units)} units via {self.method}; "
                f"median {int(statistics.median(w))} words, "
                f"range {min(w)}-{max(w)}")


# --------------------------------------------------------------- HTML helpers
class _Doc(HTMLParser):
    """Flatten a document into a stream of ('h', level, text) and ('t', text)."""
    SKIP = {"script", "style", "head", "title"}
    BLOCK = {"p", "div", "br", "li", "tr", "blockquote", "section", "article"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stream, self._skip, self._h, self._buf = [], 0, None, []

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self._skip += 1
        elif tag in HEADING_TAGS:
            self._h, self._buf = tag, []
        elif tag in self.BLOCK:
            self.stream.append(("t", "\n"))

    def handle_endtag(self, tag):
        if tag in self.SKIP:
            self._skip = max(0, self._skip - 1)
        elif tag in HEADING_TAGS and self._h == tag:
            text = " ".join("".join(self._buf).split())
            self._h = None
            if looks_like_heading(text):
                self.stream.append(("h", int(tag[1]), text))
            else:
                self.stream.append(("t", " " + text + "\n"))   # it was a paragraph
        elif tag in self.BLOCK:
            self.stream.append(("t", "\n"))

    def handle_data(self, data):
        if self._skip:
            return
        if self._h:
            self._buf.append(data)
        else:
            self.stream.append(("t", data))


def _plain(stream):
    return "".join(x[1] for x in stream if x[0] == "t")


# ---------------------------------------------------------------- EPUB access
def _epub_spine(path):
    """[(href, bytes)] in reading order, falling back to archive order."""
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        docs = [n for n in names if n.lower().endswith((".xhtml", ".html", ".htm"))]
        order, base = {}, ""
        opfs = [n for n in names if n.lower().endswith(".opf")]
        if opfs:
            opf = opfs[0]
            base = os.path.dirname(opf)
            raw = z.read(opf).decode("utf-8", "replace")
            ids = dict(re.findall(r'<item\b[^>]*\bid="([^"]+)"[^>]*\bhref="([^"]+)"', raw))
            ids.update({i: h for h, i in
                        re.findall(r'<item\b[^>]*\bhref="([^"]+)"[^>]*\bid="([^"]+)"', raw)})
            for i, m in enumerate(re.finditer(r'<itemref[^>]*\bidref="([^"]+)"', raw)):
                href = ids.get(m.group(1))
                if href:
                    full = os.path.normpath(os.path.join(base, href)).replace("\\", "/")
                    order[full] = i
        docs.sort(key=lambda n: order.get(n, 10_000))
        return [(n, z.read(n)) for n in docs]


def epub_meta(path):
    """dc:title and dc:creator straight from the book, so nothing depends on
    the config being filled in correctly."""
    out = {}
    try:
        with zipfile.ZipFile(path) as z:
            opfs = [n for n in z.namelist() if n.lower().endswith(".opf")]
            if not opfs:
                return out
            raw = z.read(opfs[0]).decode("utf-8", "replace")
            for key, tag in (("title", "title"), ("creator", "creator")):
                m = re.search(rf"<dc:{tag}[^>]*>(.*?)</dc:{tag}>", raw, re.S | re.I)
                if m:
                    v = " ".join(re.sub(r"<[^>]+>", "", m.group(1)).split())
                    # some files carry a GUID where the title should be
                    if v and not re.fullmatch(r"[0-9a-f]{16,}", v, re.I):
                        out[key] = v
    except Exception:
        pass
    return out


def _epub_toc(path):
    """[(label, href)] from an EPUB3 nav or an EPUB2 NCX, in document order."""
    out = []
    with zipfile.ZipFile(path) as z:
        for name in z.namelist():
            low = name.lower()
            if low.endswith("toc.ncx"):
                raw = z.read(name).decode("utf-8", "replace")
                for m in re.finditer(r"<navPoint\b.*?</navPoint>", raw, re.S):
                    blk = m.group(0)
                    lab = re.search(r"<text>(.*?)</text>", blk, re.S)
                    src = re.search(r'<content[^>]*\bsrc="([^"]+)"', blk)
                    if lab and src:
                        out.append((re.sub(r"<[^>]+>", "", lab.group(1)).strip(),
                                    src.group(1)))
                if out:
                    return out
        for name in z.namelist():
            if not name.lower().endswith((".xhtml", ".html")):
                continue
            raw = z.read(name).decode("utf-8", "replace")
            if 'epub:type="toc"' not in raw and "<nav" not in raw:
                continue
            nav = re.search(r"<nav\b[^>]*>.*?</nav>", raw, re.S)
            if not nav:
                continue
            for href, inner in re.findall(r'<a\b[^>]*\bhref="([^"]+)"[^>]*>(.*?)</a>',
                                          nav.group(0), re.S):
                lab = " ".join(re.sub(r"<[^>]+>", "", inner).split())
                if lab:
                    out.append((lab, href))
            if out:
                return out
    return out


# --------------------------------------------------------------------- scoring
# Short-chapter books are real (Joy of Agility has a hundred of them), so the
# band starts low; the penalty below it is what keeps a subsection-level split
# from winning.
TARGET_LO, TARGET_HI = 500, 12000          # a unit that reads like a chapter
FREE_DISPERSION = 4.0                      # max/median below this costs nothing
AUTO_PATTERN_BELOW = 0.75                  # only read structure out of the text
                                           # when the markup scored worse than this
AUTO_PATTERN_FLOOR = 0.60                  # and only trust the result this far up


def score_split(units, total_words, min_units, min_words, own_headings=None):
    """
    How good is this way of cutting the book, judged on the units it actually
    produces? Multiplicative, so any one bad property sinks the candidate.

    The four properties are what actually went wrong on real books: units too
    small (a heading level that marks subsections), one unit swallowing a whole
    novel (an omnibus whose inner books have no headings), half the text
    falling outside any unit, and a long tail of fragments.
    """
    if len(units) < min_units:
        return 0.0, {}
    w = sorted(u.words for u in units)
    med = statistics.median(w)
    if med <= 0:
        return 0.0, {}

    # size: 1.0 inside the target band, decaying by octaves outside it
    if TARGET_LO <= med <= TARGET_HI:
        size = 1.0
    elif med < TARGET_LO:
        size = 1.0 / (1.0 + math.log2(TARGET_LO / med))
    else:
        size = 1.0 / (1.0 + math.log2(med / TARGET_HI))

    ratio = w[-1] / med
    disp = 1.0 if ratio <= FREE_DISPERSION else 1.0 / (1.0 + math.log2(ratio / FREE_DISPERSION))

    frag = 1.0 - sum(1 for x in w if x < min_words) / len(w)
    cover = min(1.0, sum(w) / total_words) if total_words else 0.0

    # A heading level is only credible as "the chapter level" if it has roughly
    # as many headings as the split has units. A level with one instance that
    # nonetheless yields forty units is borrowing all its cuts from the levels
    # above it, and picking it just shifts a chapter boundary at random.
    cred = 1.0 if own_headings is None else min(1.0, own_headings / len(units))

    s = size * disp * (0.25 + 0.75 * frag) * (0.25 + 0.75 * cover) * (0.2 + 0.8 * cred)
    return s, dict(n=len(units), median=int(med), ratio=round(ratio, 1),
                   frag=round(1 - frag, 2), cover=round(cover, 2),
                   cred=round(cred, 2), score=round(s, 3))


# ----------------------------------------------------------- detection tiers
def _heading_candidates(docs, min_units, min_words):
    """One candidate split per heading level. Choosing between them is scoring's job."""
    stream = []
    for _, data in docs:
        p = _Doc()
        try:
            p.feed(data.decode("utf-8", "replace"))
        except Exception:
            continue
        stream.extend(p.stream)
        stream.append(("t", "\n"))

    counts = collections.Counter(x[1] for x in stream if x[0] == "h")
    out = []
    for lvl in sorted(counts):
        cuts = _split_at(stream, lvl)
        units, group = [], None
        for hlvl, label, text in cuts:
            n = len(text.split())
            if hlvl is not None and hlvl < lvl:
                group = label
                if n >= min_words:
                    units.append(Unit(len(units) + 1, label, text, None))
            elif n >= 30:
                units.append(Unit(len(units) + 1,
                                  label or f"Section {len(units) + 1}", text, group))
        if not units:
            continue
        above = sorted(l for l in counts if l < lvl)
        note = f"heading level h{lvl} ({counts[lvl]} found)"
        if above:
            note += f"; h{above[-1]} treated as grouping"
        out.append((f"headings-h{lvl}", units, note, counts[lvl]))
    return out


def split_matter(units, min_words, title=None):
    """
    Separate apparatus pages from chapters. They keep their text — the words in
    a preface are still English — but they must not consume a chapter number,
    or every FIRST APPEARANCE after them is off by one.
    """
    total = len(units)
    chapters, matter = [], []
    for pos, u in enumerate(units, 1):
        if looks_like_matter(u.label, u.words, pos, total, min_words, title):
            matter.append(u)
        else:
            chapters.append(u)
    if len(chapters) < max(3, total // 3):     # refuse to gut the book
        return units, []
    for i, u in enumerate(chapters, 1):
        u.index = i
    for i, u in enumerate(matter, 1):
        u.index = -i                            # negative: outside the sequence
    return chapters, matter


def _split_at(stream, level):
    """[(heading_level|None, label|None, text)] cut at every heading <= level."""
    out, cur_lvl, cur_lab, buf = [], None, None, []
    for item in stream:
        if item[0] == "h" and item[1] <= level:
            out.append((cur_lvl, cur_lab, "".join(buf)))
            cur_lvl, cur_lab, buf = item[1], item[2], []
        elif item[0] == "t":
            buf.append(item[1])
    out.append((cur_lvl, cur_lab, "".join(buf)))
    # Empty cuts are kept: a part heading carries no text of its own but still
    # has to be seen, or the grouping silently stops updating.
    return out


def _by_toc(path, docs, min_units, min_words):
    """Use the declared table of contents, but only if it is not degenerate."""
    toc = _epub_toc(path)
    if len(toc) < min_units:
        return None, []
    by_name = {}
    for name, data in docs:
        p = _Doc()
        try:
            p.feed(data.decode("utf-8", "replace"))
        except Exception:
            continue
        by_name[os.path.basename(name)] = _plain(p.stream)

    units = []
    for label, href in toc:
        base = os.path.basename(href.split("#")[0])
        text = by_name.get(base)
        if text is None:
            continue
        units.append(Unit(len(units) + 1, label, text))
    # a TOC that points many entries at the same file cannot be split further
    seen, dedup = set(), []
    for u in units:
        key = u.text[:200]
        if key in seen:
            continue
        seen.add(key)
        u.index = len(dedup) + 1
        dedup.append(u)
    kept = [u for u in dedup if u.words >= min_words]
    if len(kept) < min_units:
        return None, []
    for i, u in enumerate(kept, 1):
        u.index = i
    return kept, [f"{len(toc)} table-of-contents entries"]


_INVISIBLE = "\ufeff\u200b\u200e\u200f\u00a0"


def _label_for(stream, text, ordinal):
    """
    A chapter name, never a filename. The first heading if the document has
    one; otherwise the first line that reads like a title; otherwise a plain
    ordinal, which at least does not lie.
    """
    def clean(v):
        return " ".join((v or "").strip(_INVISIBLE).split())

    head = clean(next((x[2] for x in stream if x[0] == "h" and clean(x[2])), ""))
    if head:
        return head
    for line in text.split("\n")[:40]:
        line = clean(line)
        if line and looks_like_heading(line):
            return line
    return f"Section {ordinal}"


def _by_spine(docs, min_units, min_words):
    units = []
    for name, data in docs:
        p = _Doc()
        try:
            p.feed(data.decode("utf-8", "replace"))
        except Exception:
            continue
        text = _plain(p.stream)
        if len(text.split()) < min_words:
            continue
        units.append(Unit(len(units) + 1,
                          _label_for(p.stream, text, len(units) + 1), text))
    if len(units) < min_units:
        return None, []
    return units, ["one unit per document"]


def _shape(line):
    """A line's skeleton: 'Skill #4: Be More Than A Coder' -> 'W #N:'."""
    toks = line.split()[:2]
    out = []
    for t in toks:
        t = re.sub(r"\d+", "N", t)
        t = re.sub(r"[A-Za-z\u0400-\u04ff]{2,}", "W", t)
        out.append(t)
    return " ".join(out)


def _auto_pattern_candidates(text, min_units, min_words, limit=3):
    """
    Some EPUBs carry no markup at all — one <p> per paragraph and nothing else,
    typical of PDF and DOCX conversions. The chapter titles are still there, as
    ordinary lines. Rather than matching on the word "chapter", find whatever
    shape repeats in heading position and let the scorer judge the result.
    """
    lines = text.split("\n")
    heads = [(i, " ".join(l.split())) for i, l in enumerate(lines)
             if l.strip() and looks_like_heading(" ".join(l.split()))]
    if len(heads) < min_units:
        return []
    groups = collections.defaultdict(list)
    for i, l in heads:
        groups[_shape(l)].append((i, l))

    out = []
    for shape, hits in sorted(groups.items(), key=lambda kv: -len(kv[1]))[:limit * 3]:
        if len(hits) < min_units:
            continue
        units, prev, prev_label = [], 0, None
        for i, label in hits:
            body = "\n".join(lines[prev:i])
            if len(body.split()) >= 30:
                units.append(Unit(len(units) + 1, prev_label or "Front matter", body))
            prev, prev_label = i + 1, label
        body = "\n".join(lines[prev:])
        if len(body.split()) >= 30:
            units.append(Unit(len(units) + 1, prev_label or "Front matter", body))
        if len(units) >= min_units:
            out.append((f"auto-pattern[{shape}]", units,
                        f"repeating line shape {shape!r}, {len(hits)} occurrences", None))
        if len(out) >= limit:
            break
    return out


def _by_pattern(text, pattern, min_units, min_words):
    try:
        rx = re.compile(pattern, re.I | re.M)
    except re.error as e:
        return None, [f"chapter_pattern is not a valid regex: {e}"]
    parts, last, label = [], 0, None
    for m in rx.finditer(text):
        parts.append((label, text[last:m.start()]))
        label = " ".join(m.group(0).split())
        last = m.end()
    parts.append((label, text[last:]))
    units = [Unit(0, lab or "Front matter", t)
             for lab, t in parts if len(t.split()) >= min_words]
    if len(units) < min_units:
        return None, []
    for i, u in enumerate(units, 1):
        u.index = i
    return units, ["user-supplied chapter_pattern"]


# --------------------------------------------------------------------- loader
def _cfg(cfg, section, key, default):
    try:
        return cfg[section][key]
    except (KeyError, TypeError):
        return default


def load(path, cfg=None, verbose=True):
    """Load a book into units. Never raises on a structureless file."""
    min_units = int(_cfg(cfg, "source", "min_units", 3))
    min_words = int(_cfg(cfg, "source", "min_unit_words", 250))
    pattern = _cfg(cfg, "source", "chapter_pattern", None)
    forced = _cfg(cfg, "source", "method", None)

    ext = os.path.splitext(path)[1].lower()
    if ext not in (".epub",):
        raise ValueError(f"unsupported book format {ext!r}; epub is supported today")

    docs = _epub_spine(path)
    if not docs:
        raise ValueError(f"no readable documents inside {path}")
    total_words = len(_whole(docs).split())

    # An explicit pattern is an instruction, not a candidate.
    if pattern and (not forced or forced == "pattern"):
        units, why = _by_pattern(_whole(docs), pattern, min_units, min_words)
        if units:
            m = epub_meta(path)
            chapters, matter = split_matter(units, min_words, m.get("title"))
            return _finish(chapters, "pattern", why, min_words, total_words,
                           matter, verbose, meta=m)

    whole = _whole(docs)
    candidates = list(_heading_candidates(docs, min_units, min_words))
    for name, fn in (("toc", lambda: _by_toc(path, docs, min_units, min_words)),
                     ("spine", lambda: _by_spine(docs, min_units, min_words))):
        units, why = fn()
        if units:
            candidates.append((name, units, why[0] if why else "", None))

    if forced:
        picked = [c for c in candidates
                  if c[0] == forced or c[0].startswith(forced + "-")]
        if not picked and forced != "auto":
            raise ValueError(
                f"[source] method = {forced!r} but this book has no usable "
                f"{forced} structure. Available: "
                + (", ".join(sorted(c[0] for c in candidates)) or "none")
                + ". Remove the setting to let the scorer choose.")
        candidates = picked

    meta = epub_meta(path)
    scored = []
    for name, units, note, own in candidates:
        chapters, matter = split_matter(units, min_words, meta.get("title"))
        sc, detail = score_split(chapters, total_words, min_units, min_words, own)
        scored.append((sc, name, chapters, matter, note, detail))
    scored.sort(key=lambda x: -x[0])

    # Reading structure out of the running text is a rescue for EPUBs that
    # carry no markup at all, not a rival to markup that works. A page-number
    # pattern will happily score well on a book whose table of contents was
    # already fine, so only reach for it when nothing else did the job.
    # An explicit method is an instruction: never quietly answer it with a
    # different tier. The rescue only runs when the choice was left open.
    if (not forced or forced == "auto") and (
            not scored or scored[0][0] < AUTO_PATTERN_BELOW):
        rescued = []
        for name, units, note, own in _auto_pattern_candidates(whole, min_units,
                                                               min_words):
            chapters, matter = split_matter(units, min_words, meta.get("title"))
            sc, detail = score_split(chapters, total_words, min_units, min_words, own)
            # A weak text pattern is usually page numbers. Better a coarse split
            # from the markup, or an honest single unit, than a hundred
            # fragments cut at page breaks.
            if sc >= AUTO_PATTERN_FLOOR:
                rescued.append((sc, name, chapters, matter, note, detail))
        if rescued:
            scored.extend(rescued)
            scored.sort(key=lambda x: -x[0])

    table = [dict(method=n, **d) for sc, n, _, _, _, d in scored if d]
    if scored and scored[0][0] > 0:
        sc, name, chapters, matter, note, detail = scored[0]
        return _finish(chapters, name, [note] if note else [], min_words,
                       total_words, matter, verbose, table, meta=meta)

    if forced:
        raise ValueError(f"[source] method = {forced!r} produced no usable split "
                         f"for this book. Remove the setting to let the scorer choose.")
    book = Book([Unit(1, "Whole book", whole)], "single",
                ["no chapter structure found — per-unit statistics will be "
                 "meaningless. Set [source] chapter_pattern in book.toml if the "
                 "book marks chapters in the running text."], scores=table)
    if verbose:
        _report(book)
    return book


def _finish(units, method, notes, min_words, total_words, matter, verbose,
            table=None, meta=None):
    book = Book(units, method, notes, matter, table)
    book.meta = meta or {}
    w = sorted(u.words for u in units)
    if len(units) < 5 or statistics.median(w) > TARGET_HI:
        book.notes.append("coarse split — few, very large units. Per-chapter "
                          "statistics will be rough; try [source] chapter_pattern "
                          "if the book marks sections in the running text.")
    if matter:
        book.notes.append(f"{len(matter)} apparatus page(s) kept out of the "
                          f"chapter count: " + ", ".join(u.label[:28] for u in matter[:6]))
    if verbose:
        _report(book)
    return book


CLOSE_CALL = 0.05          # scores this near each other are not a real preference


def close_calls(scores):
    """
    Runners-up the score cannot honestly separate.

    The score is an invented number, so the size of a gap between two
    candidates means nothing to a reader. What means something is what the two
    splits look like — how many chapters, how long — so that is what gets
    reported, and the choice is handed back instead of being made silently by a
    threshold.
    """
    if not scores:
        return []
    top = scores[0]
    best = top.get("score", 0)
    out = []
    for r in scores[1:]:
        if r.get("score", 0) <= 0 or best - r["score"] > CLOSE_CALL:
            continue
        # Two routes to the same split are not a choice. Only mention an
        # alternative that would actually read differently.
        dn = abs(r["n"] - top["n"]) / max(top["n"], 1)
        dm = abs(r["median"] - top["median"]) / max(top["median"], 1)
        if dn >= 0.2 or dm >= 0.3:
            out.append(r)
    return out


def override_for(method):
    """What to put in [source] method to force a candidate."""
    return method.split("-")[0].split("[")[0]


def _report(book):
    print(f"  structure: {book.summary}", file=sys.stderr)
    for n in book.notes:
        print(f"    {n}", file=sys.stderr)
    for row in close_calls(book.scores):
        print(f"    close call: '{row['method']}' would give {row['n']} units of about "
              f"{row['median']} words \u2014 to use it, set [source] method = "
              f"\"{override_for(row['method'])}\"", file=sys.stderr)


def _whole(docs):
    out = []
    for _, data in docs:
        p = _Doc()
        try:
            p.feed(data.decode("utf-8", "replace"))
        except Exception:
            continue
        out.append(_plain(p.stream))
    return "\n".join(out)


if __name__ == "__main__":
    b = load(sys.argv[1])
    print(b.summary)
    for u in b.units[:5] + (b.units[-2:] if len(b.units) > 7 else []):
        print(f"  {u.index:>3}  {u.label[:52]:<52} {u.words:>6}w"
              + (f"   [{u.group}]" if u.group else ""))
