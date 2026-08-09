# book2anki

A Claude Code plugin that turns a book you are reading into a graded Anki
vocabulary deck. **English books, Russian translations** — the card fields, the
card templates and the script check are all built around that pair, and it is
not a setting.

It is built around one goal: **reading that particular book without a
dictionary.** Every design decision follows from it. Words are ordered by the
chapter where they first appear, so you can study a chapter's vocabulary and
then read that chapter. Quotes come from the book itself, so the word arrives
attached to the sentence you are about to meet.

Reading a book in another language, or translating into another one, is a
different plugin — `book_source.py` would carry over, but the CEFR wordlists,
the transcription table and the morphology would not.

---

## Contents

- [What you get](#what-you-get)
- [Install](#install)
- [Quick start](#quick-start)
- [The commands](#the-commands)
- [How state is kept](#how-state-is-kept)
- [Card anatomy](#card-anatomy)
- [Configuration](#configuration)
- [Chapters, whatever the book calls them](#chapters-whatever-the-book-calls-them)
- [Why the book stays out of the source](#why-the-book-stays-out-of-the-source)
- [Using it on another book](#using-it-on-another-book)
- [Modules](#modules)
- [Licence](#licence)

---

## What you get

Two card types in two decks:

```
Your Book                 recognition cards, one per word
Your Book::Gap            gap-in-context cards, C1/C2 and sense traps only
```

The Gap subdeck is separate so you can hold its new-cards-per-day at zero until
you have been through the recognition pass for a chapter. A gap card for a word
you have never studied is a guaranteed lapse, not a review.

Alongside the `.apkg` you can generate two HTML preview pages, so you can judge
the cards in a browser before importing anything.

---

## Install

```
/plugin marketplace add jaycrystall/bookworming
/plugin install book2anki@bookworming
```

Python 3.11 or newer — `tomllib` is stdlib from 3.11.

```bash
pip install -r requirements.txt
python -m spacy download en_core_web_sm
```

Then, before anything else:

```
/book2anki:doctor
```

It checks every stage rather than only the first, which is the point: a build
that dies on a missing `genanki` after forty cards are written is the failure it
exists to prevent. It also flags the case that reads as a missing dependency but
is not — the packages in a virtualenv and Claude Code started without it. For
that, set `[tool] python` in `book.toml` and call scripts through `bin/b2a`, which
resolves the interpreter itself.


Only the one-off profiling step needs the heavy dependencies. Everything you run
day to day is standard library plus `genanki`.

---

## Quick start

Make a directory for the book, put your own EPUB in it as `book.epub`, then:

```
/book2anki:analyse                 once — profile the book
/book2anki:select                  emit a batch of 100 words to vet
    ... mark the file: + keep, - strike ...
/book2anki:select accept <file>    read your marks back
/book2anki:process                 regroup by chapter, pick quotes, build the plan
/book2anki:generate                write the cards, one slice per context
/book2anki:verify                  an independent reader checks the cards
/book2anki:build                   compile the .apkg
```

`select` can be run for every batch before any of them is marked, so the vetting
is one sitting rather than an interruption between generation runs. `process` is
idempotent — run it whenever more words have been approved.


## The commands

They have very different costs, which is why they are separate files run at
separate times.

| command | when | what it costs |
|---|---|---|
| `/book2anki:doctor` | first, and after any import error | seconds |
| `/book2anki:analyse` | once per book | minutes — the only step needing spaCy |
| `/book2anki:select` | per batch | seconds, then your attention |
| `/book2anki:process` | after each batch | seconds |
| `/book2anki:generate` | the dispatcher | cheap; the slices it launches are not |
| `/book2anki:create` | one slice | the expensive step, in its own context |
| `/book2anki:verify` | before every build | one pass per card, ever — verdicts are cached |
| `/book2anki:build` | constantly | seconds |
| `/book2anki:check` | any time | seconds — audits detection over a whole shelf; `--write-expect` records what it found, `--expect` compares a later run and fails on drift |

### analyse

Lemmatises the book, maps every content word to a CEFR level from the bundled
wordlists, extracts phrasal verbs from the dependency parse, looks up the
transcription, and records where each word first appears and how often it recurs.

It also flags — and **flagging is all it does**. Nothing is ever removed from the
pool. A token unknown to `wordfreq` at four or more characters is almost always
damage from the EPUB conversion (`clich` from a mangled *cliché*); a word tagged
as a proper noun that appears in no wordlist is a name; a word far more frequent
here than in modern English is usually a coinage. Any of these makes a word
arrive **pre-struck** in the vetting file, marked `-` with the reason on the line,
gathered in a block at the end. You flip any of them back with one keystroke.
`keep_words` and `drop_words` in the config force the mark either way.

### select

Subtracts three things from the pool: words with a card, words already offered,
and words already struck — all read from `state.log`. Then sorts by first
appearance, checks a usable quote exists, and writes the batch.

A batch is 100 words, which is one sitting. Since the offer is recorded, every
batch can be emitted before any is marked, so the vetting need not be interleaved
with generation at all.

Vet it yourself. The plugin flags what it distrusts and explains why, but only
you know which words you already have.

### process

The seam between the two halves, and it re-groups on purpose: vetting is filed by
**level** because a hundred words of one level is one decision repeated,
generation is filed by **chapter** because the deck exists to let the book be read
in order.

While it has every approved word in hand it also picks each quote once, in bulk,
and writes the plan. After it runs a card writer needs nothing but its own slice.
Idempotent — run it after every batch.

### generate

The dispatcher. It claims rows from the plan and launches one agent per slice,
and it never sees a card: cards already written are of no use to the next slice,
and keeping them in the window is what filled it on the first real run and stopped
a book being finishable.

Rows are independent, so `[generate] parallel` of them run at once.

### create

One slice, 30–35 words, in its own context. The card content is written as a
compact text block per word and converted; the level, part of speech,
transcription and tags are joined in from the profile rather than retyped, so
there is nothing to keep in step.

### build

Lints, enriches from the EPUB, compiles. Run it after every slice — it takes
seconds, and the linter catches a malformed register verdict or a mismatched
example count before the mistake multiplies across a batch.

```bash
/book2anki:build
```

| flag | effect |
|---|---|
| `--preview out/preview.html` | also write both preview pages |
| `--no-quotes` | statistics only; useful for sharing a build without book text |
| `--no-cloze` | recognition cards only, no Gap deck |
| `--flat` | do not fold the lower blocks into DETAILS |
| `--strict` | refuse to build when the linter finds anything |

---

## How state is kept

Nothing is inferred from which files happen to exist. Two written records decide
everything, and both are plain text you can read and grep.

**`state.log`** is an append-only ledger of words that have **left** the pool, so
what is still available is the profile minus this file. A word's state is its
last row.

```
word    state     step      batch          date              note
stereo  offered   vet       b1/batch-01    2026-08-08T10:31
stereo  struck    process   b1/batch-01    2026-08-08T11:29  already know
stereo  pool      unstrike  -              2026-08-08T11:44  restored by hand
```

Two things follow. Every batch can be emitted **before** any of them is marked,
because being offered leaves a trace — so the vetting is one sitting rather than
an interruption between every generation run. And a word struck by mistake comes
back with `state.py --unstrike <word>`, one appended row, with the batch and the
reason still on the record.

**`plan.tsv`** is the work order for generation: one row per slice, generated by
`process` from the words actually approved. Its length is whatever the book gave.
Rows are independent, so several can be claimed and written at once; `plan.py`
hands them out, refuses to mark a row done if its file is absent, and releases
anything a crash left claimed.

```
python3 scripts/plan.py                    show the plan
python3 scripts/plan.py --claim 3          take three rows
python3 scripts/plan.py --done slice-04
python3 scripts/plan.py --release-stale 90
```

## Card anatomy

### Recognition card

The front is the word alone. The back looks like this, with everything below
IN THE WILD folded away by default so routine reviews stay short:

```
┌──────────────────────────────────────────────────────────┐
│ fret                                                     │
│ ──────────────────────────────────────────────────────── │
│ verb · /fret/                        ( C1 )  ( MIXED )   │
│                                                          │
│ DESCRIPTION                                              │
│ To worry continuously about small things, turning the    │
│ worry over in your mind instead of acting on it.         │
│                                                          │
│ TRANSLATION                                              │
│ беспокоиться по мелочам, изводить себя, дёргаться        │
│                                                          │
│ FROM THE BOOK                                            │
│ │ I've been fretting about it the past three days, to    │
│ │ the point where I can't enjoy my food.                 │
│ │ Ch. 12 — the dated transitive form appears later       │
│                                                          │
│ IN THE WILD                                              │
│  • Stop fretting about the code review — it will land    │
│    tomorrow.                                             │
│  • She fretted over every comma in the contract.         │
│  • Don't let the raw numbers fret you; the trend is      │
│    what matters.                                         │
│ ──────────────────────────────────────────────────────── │
│ DETAILS                                              +   │
└──────────────────────────────────────────────────────────┘
```

DETAILS stays folded and nothing opens it on a schedule. That is deliberate:
Anki exposes no scheduling state to a card template, so "reveal once the word is
mature" would mean a tag you add by hand in the browser, and this plugin never
touches your collection. The reference layer is a lookup surface — reach it from
the card browser when the word turns up somewhere that is not the book.

Opening DETAILS reveals the reference material:

```
COLLOCATIONS
fret about / over sth · quit fretting · don't let it fret you (dated)

WORD FAMILY
fretful (adj — restless and complaining, most often of a baby) ·
fretfully · fretting (n). Not related: a fret (n) = the ridge on a
guitar neck.

SYNONYMS
worry · fuss · stew (informal) · agonize (stronger) · brood (darker,
more inward) · chafe (at a restriction)

ANTONYMS
relax · rest easy · take it in one's stride · shrug sth off

FALSE FRIENDS
A fret is also the metal ridge on a guitar neck, and fretwork is carved
openwork — separate words that happen to look the same.

REGISTER
Mixed — the intransitive verb is safe and warm-informal. The transitive
form, 'don't let it fret you', is recognition only: dated since about
1900.

STATISTICS
FIRST APPEARANCE   Chapter 12 of 39
FREQUENCY          14× in the book — Ch. 12, 19, 21, 23, 28, 31, 32, 35 +3 more
```

One quote, not two, and taken from the chapter where the word first appears —
never from later. Study is ordered by chapter, so an unrestricted search spoiled
78% of cards on a real run. About one word in ten has no usable sentence in its
own chapter and simply loses the block.

Three of those blocks do work you will not find in a dictionary export.
**Synonyms** carry distinction notes, because at C1 the whole learning is in the
difference between near-synonyms. **Register** opens with a verdict — one of
`Safe to use`, `Use with care`, `Recognition only`, `Mixed` — rendered as a chip
next to the level; without it a deck built from a 1961 novel quietly teaches you
to write like its narrator. **Statistics** tells you when the word will first
block you and how often it comes back.

### Gap card

Generated for C1/C2 words and anything tagged as a sense trap. The front blanks
the word out of a real sentence from the book, keeping the first letter and the
length, with the translation as a hint:

```
FILL THE GAP
│ I've been f_______ about it the past three days, to the
│ point where I can't enjoy my food.

беспокоиться по мелочам, изводить себя, дёргаться
```

The back restores the sentence and shows the word with its definition.

### Card source

Cards are written as a compact text slice and converted; the module is generated,
never hand-edited:

```
= fret
def To worry continuously about small things, turning the worry over in your
    mind instead of acting on it.
ru  беспокоиться по мелочам, изводить себя, дёргаться
ex  Stop fretting about the code review — it will land tomorrow.
ex  She fretted over every comma in the contract for a week.
ex  Don't let the raw numbers fret you; the trend is what matters.
col fret about / over sth · quit fretting · don't let it fret you (dated)
syn worry · fuss · stew (informal) · agonize (stronger) · brood (darker)
reg Mixed — the intransitive verb is safe, the transitive is recognition only.
```

The level, part of speech, transcription and tags are not in the format: they are
joined in from `profile.json`, so nothing can restate them differently, and the
transcription is a dictionary lookup rather than a guess. The converter refuses
on a missing verdict, fewer than three examples, an unknown headword, an unknown
tag, or a field containing a script that is neither Latin nor Cyrillic.

The generated module looks like this:

```python
CARDS = [
dict(Word="fret", POS_IPA="verb · /fret/", Level="C1",
 Definition_EN="To worry continuously about small things, turning the worry "
               "over in your mind instead of acting on it.",
 Translation_RU="беспокоиться по мелочам, изводить себя, дёргаться",
 Book_Ref="Ch. 12, 19 and 21 — a character has been fretting for three days; "
          "later the dated transitive form, 'don't let it fret you'.",
 Examples=["Stop fretting about the code review — it will land tomorrow.",
           "She fretted over every comma in the contract for a week.",
           "Don't let the raw numbers fret you; the trend is what matters."],
 Collocations="fret about / over sth · quit fretting · don't let it fret you (dated)",
 Word_Family="fretful (adj — restless and complaining, most often of a baby) · "
             "fretfully · fretting (n). Not related: a fret (n) = the ridge on "
             "a guitar neck.",
 Synonyms="worry · fuss · stew (informal) · agonize (stronger) · brood (darker)",
 Antonyms="relax · rest easy · take it in one's stride · shrug sth off",
 Register="Mixed — the intransitive verb is safe and warm-informal. The "
          "transitive form, 'don't let it fret you', is recognition only: "
          "dated since about 1900.",
 Tags="pos::verb"),
]
```

The quotes, the statistics and the chapter tag are **not** written here. They are
filled from your EPUB at build time. See
[`skills/book2anki/reference/card-spec.md`](skills/book2anki/reference/card-spec.md)
for the full field list and
[`writing-standards.md`](skills/book2anki/reference/writing-standards.md) for how
each block is written.

### Editing a card later

Note identity is the headword, not the field contents, so fixing a definition
and rebuilding *updates* the existing note in Anki and keeps its review history.
The one thing you must not do is change a card's `Word` after it is in your
collection — that creates a new note and orphans the old one.

---

## Configuration

Everything book-specific lives in `book.toml`, created from
[`templates/book.toml`](templates/book.toml) on the first `analyse`:

```toml
[book]
title  = ""                   # blank: use the epub's own title
epub   = "book.epub"

[deck]
name       = ""               # blank: use the epub's own title
gap        = "::Gap"          # "" keeps the gap cards in the main deck
tag_prefix = ""               # blank: derived from the deck name; tags become <prefix>::ch12
unit_word  = "ch."            # how a unit is named on the card

[select]
levels          = ["B1", "B2", "C1", "C2"]
min_occurrences = 2
order           = "chapter"   # chapter | level | frequency
batch           = 100         # default size of `select --emit`; one sitting.
                              # Card-writing slices are smaller still, 30-35

[source]
min_units      = 3            # fewer than this and a detection candidate is not believed
min_unit_words = 250          # guards against headings used for scene breaks
matter_words   = "count"      # apparatus pages keep their words but take no chapter number
# method          = "headings"          # force one candidate; fails loudly if absent
# chapter_pattern = "^\\s*ГЛАВА\\s+\\d+\\s*$"   # last resort

[filters]
auto_drop_ratio = 300         # pre-strike above this book/modern frequency ratio
review_ratio    = 25          # flag for a look above this
common_cap      = 2000        # a headword this frequent is capped at B2
min_length      = 3           # ignore shorter tokens
drop_words = []               # force these to arrive pre-struck
keep_words = []               # force these to arrive proposed

[tool]
# python = "~/Flashcards/.venv/bin/python"   # which interpreter has the packages

[generate]
slice    = 35                 # words per slice: one agent reply
parallel = 3                  # slices at once; the limit is your usage window

[quotes]
min_words = 9
max_words = 26
count      = 1                # one chapter rarely holds two usable sentences
look_ahead = 0                # chapters past first appearance; 0 = spoiler-free

[cloze]
levels = ["C1", "C2"]
tags   = ["trap::"]

[phrasal]
enabled         = true
min_occurrences = 2
```

Anki model and deck ids are hashed from `tag_prefix`, so two books never
collide.

---

## Chapters, whatever the book calls them

Books disagree about everything. A chapter may be headed `Chapter 12`, `XII`,
`Twelve`, `Глава 3`, `The Gift of the Magi`, or nothing at all. Plenty of EPUBs
carry a table of contents that is empty, truncated, or lists only the title.

So nothing here matches on the word "chapter", and nothing needs a number in a
heading. Every heading level, the declared table of contents and the spine each
produce a candidate split, plus two more when they are needed:

| candidate | what it uses |
|---|---|
| `headings-hN` | heading tags, one candidate per level |
| `toc` | the declared table of contents |
| `spine` | one unit per document |
| `pattern` | a regex you supply in `book.toml` — skips the contest entirely |
| `auto-pattern` | a repeating line shape in the running text, for EPUBs with no markup at all; a rescue, only tried when the markup scored poorly |
| `single` | the whole book, when nothing else works |

Whichever won is always reported. Each candidate is scored on the units it actually produces —
median size, how lopsided it is, how much of the book it covers, how many
fragments it leaves, and whether that heading level is credible as the chapter
level. The best one wins, and when two are too close to separate the report says so
and shows what each would look like. A file with no structure at all becomes
one unit and says so too. Setting `method` forces a candidate — and fails
loudly if that candidate does not exist, rather than quietly using another.

Scoring rather than guessing is what makes this survive real books. Across a
forty-one book test set it took an interview guide from 115 units of 232 words
down to 13 of 1,855, and a Witcher omnibus from a split that hid an entire
170,000-word novel inside one "chapter" to 139 units with a sane spread.

Chapter names come from the book, never from the filesystem: the first heading
in the document, else the first line that reads like a title, else a plain
ordinal. The book's own `dc:title` and `dc:creator` are read straight out of the
epub, so a blank `title` in the config is the sensible default rather than a
mistake.

Apparatus pages — contents, copyright, acknowledgements, advance praise — are
split off. Their words still count towards the vocabulary pool, but they never
take a chapter number, because one stray copyright page at the front puts every
later FIRST APPEARANCE off by one.

A unit's position is its index, assigned at load. Where the book numbers its own
chapters that number is echoed back, so FIRST APPEARANCE, FREQUENCY and the
`::chNN` tag agree even when unit 4 is Chapter 3 because a preface came first.

If a book still comes out wrong, `[source]` is the lever: raise
`min_unit_words`, force a tier with `method`, or give `chapter_pattern` for a
book whose structure exists only in the running text. And if everything fails,
the deck still builds — you lose the chapter statistics, and the report says so
rather than letting you find out from the cards.

## Why the book stays out of the source

Card modules never contain the book's sentences. `build` pulls them from your
own EPUB each time, and the linter fails the build if book text turns up in
`cards/`.

This is not only a licensing nicety. It means the card source is small, diffable
and shareable, while every built deck still carries real quotes — and it means
the deck rebuilds identically for anyone who owns the book.

---

## Using it on another book

Nothing in the pipeline is specific to one title. Create a new directory, drop
in the EPUB, and run `analyse`. What changes is the config: deck name, tag
prefix, the coinages under `drop_words`, the thresholds, the quote length, which
levels get gap cards.

The filters travel well but not perfectly. A novel with heavy invented
vocabulary needs a longer `drop_words` list; a badly converted EPUB produces more
`not-a-word` flags. Read the dropped list in `profile.md` on the first run of any
new book.

---

## Modules

```
book2anki/
├── commands/          the nine slash commands
├── skills/book2anki/
│   ├── SKILL.md       workflow and the four rules
│   └── reference/     card spec, writing standards, pipeline notes
├── scripts/
│   ├── doctor.py      dependency and book-directory checks
│   ├── state.py       the append-only word ledger
│   ├── process.py     regroup by chapter, precompute quotes, write the plan
│   ├── plan.py        the work order: claim, done, release
│   ├── cards_from_text.py  compact slice -> card module
│   ├── ipa.py         transcription from CMUdict
│   ├── book_source.py chapter detection: headings, toc, spine, pattern
│   ├── analyse.py     lemmatise, level, filter, profile
│   ├── select.py      emit a batch to vet, read it back
│   ├── fill_quotes.py EPUB parsing, inflections, quote selection
│   ├── add_stats.py   first appearance, frequency, chapter retagging
│   ├── build_apkg.py  note type, CSS, card templates, writer
│   ├── preview.py     the two HTML preview pages
│   ├── build_deck.py  the orchestrator
│   ├── check.py       audits chapter detection over a shelf of books
│   └── data/          the bundled CEFR wordlists
├── templates/         book.toml and an example card module
├── bin/b2a            resolves the interpreter, so a forgotten venv is not a mystery
└── requirements.txt   pinned
```

A working book directory:

```
mybook/
├── book.toml
├── book.epub                     your own copy
├── profile.json                  written by analyse
├── profile.md                    the readable report
├── state.log                     which words left the pool, when and why
├── plan.tsv / plan.md            the generation work order
├── batches/01.words              what you mark
├── batches/01.approved           what survived
├── gen/ch03/slice-01.words       a slice, with metadata
├── gen/ch03/slice-01.quotes.json its quotes, picked in advance
├── gen/ch03/slice-01.txt         what the card writer wrote
├── verify/pending.cards          cards sent for checking, shown cold
├── verify/pending.keys.json      which text was sent — do not delete
├── cards/ch03/slice-01.py        generated from it
├── gen/ch03/slice-01.verdicts.json  what the checker said, per card version
└── out/                          the .apkg and previews
```

---

## Development

```bash
cd plugins/book2anki
python3 -m unittest discover -s tests -t tests -v
```

The `-t tests` matters: the tests import their helper as a bare `_util`, so the
top-level directory has to be `tests/` or discovery fails to import any of them.

Everything the suite needs is in the standard library. On an interpreter without
`genanki` a handful of cases report as **skipped**, naming the missing package —
that is correct rather than a failure, and the totals stay the same either way,
so a suite that quietly shrinks means something is wrong.

What it covers, and why those and not others:

- **`book_source.py` is not covered by unit tests.** Its behaviour is pinned by
  a golden file instead — see `check.py --expect` — because what matters is how
  it splits real books, and a synthetic EPUB only ever has the structure whoever
  wrote it was already thinking about.
- **The verdict binding is covered from both sides.** That `--emit` writes the
  companion file `--accept` reads is pinned separately from what `--accept` does
  with it; testing only the second half leaves the first free to drift.
- **The documentation is covered where it states a fact the code can contradict**
  — the shipped defaults, the language pair, the command count.

---

## Licence

The plugin is MIT — see [LICENSE](LICENSE).

The bundled CEFR wordlists under `scripts/data/` are CC BY-SA 4.0 and keep their
own terms; see [NOTICE](NOTICE). They come from the Open Language Profiles
project: the CEFR-J Vocabulary Profile for A1–B2 and the Octanove Vocabulary
Profile for C1–C2. Words in neither list are levelled by frequency, and the
profile report tells you what share of each level was estimated that way.
