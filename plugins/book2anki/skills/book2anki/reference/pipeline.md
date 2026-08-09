# Pipeline

Each script does one thing and is already debugged. Call them; do not reimplement.

## analyse.py

```bash
python3 scripts/analyse.py --config book.toml
```

Only step needing spaCy + `en_core_web_sm` + wordfreq. Lemmatises the whole
text, maps every content word to CEFR from the bundled wordlists (CEFR-J for
A1–B2, Octanove for C1–C2), extracts phrasal verbs from the dependency parse,
and writes `profile.json` + `profile.md`.

Filters, in order of how much they can be trusted:

- **proper-noun** — mostly tagged PROPN. Reliable.
- **not-a-word** — unknown to wordfreq and 4+ characters. Catches epub damage
  such as `clich` from a mangled *cliché*. Reliable.
- **over-represented** — book frequency over modern frequency above
  `auto_drop_ratio` (default 300). At that threshold it is coinages and dated
  slang; lower down it starts eating legitimate literary vocabulary, so the
  default is deliberately high.
- **review-ratio** — the same measure between `review_ratio` and the drop
  threshold. A flag, not a drop.
- **review-lemma** — the lemma never occurs bare in the text and the lemma+POS
  pair is unknown to the wordlists. Catches lemmatiser artefacts like `clothe`
  standing in for *clothes*, but its precision is roughly one in four, so it
  only ever flags.

Anything wrongly dropped is rescued with `keep_words` in the config.

## select.py

```bash
python3 scripts/select.py --config book.toml --emit 100
python3 scripts/select.py --config book.toml --accept batches/01.words
```

`--emit` subtracts words with a card in `cards/`, and every word whose latest
state is `offered`, `approved`, `struck` or `written` (read from `state.log`).
It then sorts by first appearance, checks a usable quote exists, and writes an
editable file to `batches/NN.words`. `--accept` reads it back: `+` lines are
approved, `-` lines and deleted lines are struck — each recorded in `state.log`
with the batch, so `state.py --unstrike <word>` puts one back.

The `.orig` copy beside the batch file is how deleted lines are detected. Leave
it in place until the batch is accepted.

## book_source.py

Turns a book file into `Unit(index, label, text, group)` objects. Parses the
EPUB with nothing but `zipfile` and `html.parser`, then finds chapters through
a cascade — and this is the part to understand before debugging a badly split
book:

Every heading level, the table of contents and the spine each produce a
candidate split. `score_split` then judges them on what they actually produce:

| factor | why it is there |
|---|---|
| median size | a level marking subsections gives 200-word units; the target band is 800–12,000 words |
| dispersion (max/median) | an omnibus whose inner novels have no headings hides a 170,000-word "chapter" behind a sane median |
| fragmentation | the share of units below `min_unit_words` |
| coverage | how much of the book ends up inside a unit at all |
| credibility | a heading level with one instance that yields forty units is borrowing its cuts from the levels above it |

The factors multiply, so one bad property sinks a candidate. A regex in
`book.toml` skips the contest entirely; a book with no usable structure becomes
one unit and says so.

Nothing matches on the word "chapter" and nothing needs a number in a heading.
A heading that ends a sentence, runs past twelve words or contains dialogue
quotes is treated as a paragraph, which is what it is — badly converted EPUBs
wrap prose in `<h1>`. Grouping headings above the chosen level are kept on
`unit.group`.

Unit labels are never filenames: the first heading in the document, else the
first line that reads like a title, else a plain ordinal. `epub_meta` reads
`dc:title` and `dc:creator`, which is what identifies a title page and what the
report is headed with when the config leaves the title blank.

`split_matter` moves apparatus pages to `book.matter`: matched on the label
against a list of front- and back-matter terms, or on being a short scrap at
the very front or back. They keep their text but lose their chapter number.

`close_calls` reports runners-up the score cannot honestly separate, and it
reports them as unit counts and word lengths rather than as a difference in the
score — the score is an invented number, so a gap in it means nothing to a
reader. Alternatives that would produce a near-identical split are not
mentioned at all: two routes to the same answer are not a choice.

## check.py

`python3 check.py <dir>` runs detection over a shelf and reports suspicious
splits and close calls. No spaCy, no deck. Its thresholds describe what makes a
chapter useless for study — too few units, subsection-sized medians, one unit
many times the median — and are deliberately not tuned against any particular
set of books.

`--write-expect <file>` records what a run found — method, unit count, median
length per book. `--expect <file>` compares a later run against it and exits
non-zero on drift. Rows are keyed on the first 12 hex characters of the EPUB's
own SHA-256, so identity is content: a rename or a folder move never loses a
book's baseline, and re-downloading a book drops it out visibly rather than
letting it inherit another book's numbers.

Nothing of the sort is shipped, and shipping one would be meaningless — a
baseline only says anything about the exact books it was generated from, and the
books belong to whoever is reading them. A user who wants to notice that an
upgrade changed how their own library splits writes one now and compares after.

A scanned book with no row is **unpinned**, not untested. For any real shelf that
is the ordinary case, which is why it is reported as a single summary line rather
than one line per book.

Such a file is worth curating rather than filling: a hundred cleanly-splitting
books exercise the same path a hundred times. The entries that earn their place
are the ones the report already flagged — a suspicious split, a close call the
scorer could not honestly separate, a structural extreme, or a detection method
nothing else covers.

Development of `book_source.py` itself uses one kept at `dev/expected.tsv` — 28
books, curated on exactly those grounds. It is neither installed nor committed:
it describes one person's library and would say nothing about anyone else's, so
`.gitignore` excludes it. That means git holds no history of the numbers, and the
commit that changes detection is the only place the change will ever be recorded
— say there which book moved and how.

## fill_quotes.py

`forms(word)` generates inflections including doubled consonants (`fretting`)
and phrasal verbs (`stirred up`). `pick(units, word, hints)` ranks candidate
sentences by length first and unit hint second — length wins, because a 40-word
quote is a bad flashcard whichever chapter it comes from — then returns one per
unit where the book allows it. `units_from_ref` recovers optional numeric hints
from a Book_Ref and returns nothing for named chapters, which is fine.

## add_stats.py

`scan(units, word)` returns total occurrences and the unit indices containing
them. `first_label` renders the position using the book's own heading, and
`display_number` echoes the book's own chapter number where it has one — which
is why FIRST APPEARANCE, FREQUENCY and the `<prefix>::chNN` tag all agree even
when unit 4 is Chapter 3 because a preface came first. The tag points at first
appearance, not at the chapter of the illustrative quote, which is what makes
chapter-ordered study work.

## build_apkg.py

Note type, CSS, both card templates, and the writer. Three things here are
load-bearing and easy to break:

- `guid_for(tag_prefix, word)` — note identity is the headword, so rebuilds
  update rather than duplicate
- genanki ignores a template's deck override when writing cards, so
  `Card.write_to_db` is patched to route by template ordinal; without it the gap
  cards land in the main deck
- model and deck ids are hashed from the tag prefix, so two books never collide

## preview.py

`write(cards, path, ...)` produces two pages: the recognition card backs with
DETAILS collapsed exactly as in Anki, and the gap cards with front and back side
by side. Library only.

## build_deck.py

The orchestrator: load, lint, enrich, render. Flags worth knowing:

| flag | effect |
|---|---|
| `--preview PATH` | also write both preview pages |
| `--no-quotes` | statistics only; useful for sharing a build without book text |
| `--no-cloze` | recognition cards only, no Gap deck |
| `--flat` | do not fold the tail blocks into DETAILS |
| `--strict` | refuse to build when the linter finds anything |

## Dependencies

| step | needs |
|---|---|
| analyse | spacy, en_core_web_sm, wordfreq |
| select | stdlib |
| build | genanki |

Python 3.11+ throughout, for `tomllib`.
