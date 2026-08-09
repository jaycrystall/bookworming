---
name: book2anki
description: Build an English-Russian Anki vocabulary deck from a book the user is reading — profile an EPUB for CEFR-levelled vocabulary, vet the word list, write rich cards, and compile an .apkg. Use this skill whenever the user mentions making flashcards or an Anki deck from a book, learning the vocabulary of a novel, reading a book without a dictionary, an EPUB word list, CEFR word levels from a text, or asks about the book2anki project, book.toml, state.log, plan.tsv, card slices, or the /book2anki:* commands — even if they do not say "Anki" outright.
---

# book2anki

Turns an English book into a vocabulary deck with Russian translations, built
for **reading that book without a dictionary.** Ordered by the chapter
a word first appears in, so a slice studied is a chapter unlocked. The language
pair is fixed — it is in the field names, the card templates and the script
check, not in the config.

Two goals, and the card serves both. **Recognition** is what the review schedule
drills: word, definition, translation, the sentence from the book. **Reference**
is everything below it — collocations, word family, synonyms with their
distinctions, antonyms, false friends, register — folded into DETAILS and
reached deliberately, when you meet the word again outside the book and want to
know whether you may use it yourself.

The reference layer is not on a schedule and nothing unfolds it for you. Anki
templates cannot see the scheduler — there is no interval to test — so any
automatic reveal would have to be driven by a tag you maintain by hand, and the
pipeline does not touch your collection. Search for the word in the browser when
you want it.

## Four rules

**Never write the book's own sentences into `cards/`.** Quotes are pulled from
the user's own EPUB at build time, and only from the chapter where the word
first appears — a sentence from twenty chapters ahead spoils the book the deck
exists to serve. Your own example sentences must stay out of the book's setting.

**Call the scripts; do not reimplement them.** EPUB parsing, chapter detection,
inflection matching, quote selection, statistics and .apkg writing are solved and
debugged. Rewriting any of them inline reintroduces bugs that are already fixed.

**Follow the plan; do not invent one.** `plan.tsv` says what happens next. You
do not choose words, order or batch size. Where something is genuinely
undecidable, report both options and hand the choice back rather than picking
quietly.

**The writer never checks its own work.** Cards are verified in a separate
context that is shown the card and nothing else — no profile, no book quote, no
writing standards. If you wrote a slice, you do not verify it in the same reply,
and you do not soften a finding because you can see why the writer said it.

## The steps

Each is one file, read when that step runs. Do not load them in advance.

```
/book2anki:doctor     first, and on error steps/0-doctor.md
/book2anki:analyse    once per book      steps/1-analyse.md
/book2anki:select     per batch          steps/2-select.md
/book2anki:process    after each batch   steps/3-process.md
/book2anki:generate   the dispatcher     steps/4-generate.md
/book2anki:create     one slice          steps/generate-slice.md
/book2anki:verify     before every build steps/5-verify.md
/book2anki:build      any time           steps/6-build.md
/book2anki:check      any time           steps/7-check.md
```

Two sizes, and neither is a property of a book: a **vetting batch** is 100 words,
which is one human sitting, and a **slice** is 30–35, which is one agent reply
before the last cards thin out. Everything else — how many batches, how many
slices — is arithmetic on whatever the profile turned out to contain.

Reference, loaded only where needed: `reference/pipeline-contracts.md` (every
file format and script contract), `reference/card-spec.md` and
`reference/writing-standards.md` (the card writer only), `book_source.py` (when
a book splits badly).

## Where state lives

```
state.log     append-only ledger: which words left the pool, when, and why.
              A word's state is its last row; a strike is reversible with
              `state.py --unstrike <word>`.
plan.tsv      the work order for generation, one row per slice, generated.
profile.json  the pool, with level, part of speech, frequency and chapter.
```

Nothing is inferred from which files happen to exist. That is what lets all the
vetting be finished before any generation starts.

## One slice, one context

The dispatcher never sees a card. Cards already written are of no use to the
next slice, and keeping them in the window is what filled it on the first real
run and stopped a book being finishable. A slice writer gets four paths — its
words, its quotes, the card spec, the writing standards — and returns one line.

## What the pipeline will not do

It does not know how big a book is and must not guess. It reports scale in its
own units, computed from the profile in front of it; the decision about scope
belongs to the person looking at that book.

It holds no list of publishers, imprints or watermarks, and must not acquire
one: such a list is only ever as long as the sample it came from. When a book
behaves oddly the fix is a rule about the shape of books, or an honest report
that something is uncertain — never a string matching one file.

**It cannot tell a real verification from a rubber stamp.** Nothing
distinguishes a verdicts file written after reading every card from `= word` /
`ok` repeated forty times: `--accept` records both identically, and afterwards
`--status` and `doctor` will each say every card is checked. Verification raises
the cost of shipping a false card; it does not make it impossible, and the deck
still teaches words its reader cannot check. So do not report "verified" as
though it settled the question — report what the checker actually said, and if
it said nothing about anything, say that instead.
