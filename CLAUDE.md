# CLAUDE.md

## What this repo is

A Claude Code **plugin marketplace** (`bookworming`), currently shipping one
plugin: `book2anki`. There is no app to run. The deliverable is markdown
(commands, skills, steps, reference) plus a set of Python scripts that the skill
drives.

**There is a test suite. Run it.**

```bash
cd plugins/book2anki && python3 -m unittest discover -s tests -t tests
```

66 tests in `plugins/book2anki/tests`, stdlib-only so they run without the
virtualenv. CI runs them on Python 3.11–3.14, twice over — once with no optional
dependency present and once with genanki installed, so a test that quietly skips
itself when a package is missing is caught. README makes them the first step of
cutting a release.

```
.claude-plugin/marketplace.json    marketplace manifest — lists plugins + versions
plugins/book2anki/
├── .claude-plugin/plugin.json     plugin manifest
├── commands/*.md                  slash commands — deliberately thin
├── skills/book2anki/
│   ├── SKILL.md                   workflow + the three hard rules
│   ├── steps/*.md                 one file per pipeline step
│   └── reference/*.md             card spec, writing standards, pipeline contracts
├── scripts/*.py                   the pipeline (~3.2k lines)
├── scripts/data/                  bundled CEFR wordlists (CC BY-SA 4.0, see NOTICE)
├── templates/                     book.toml, example card module
└── bin/b2a                        interpreter shim
```

## Validating and releasing

```bash
claude plugin validate .
```

`version` is declared in **two** places — `plugins/book2anki/.claude-plugin/plugin.json`
and the entry in `.claude-plugin/marketplace.json`. Claude Code reads `plugin.json`
first, so bump both together or users keep the cached copy.

## Conventions that matter here

**Commands stay thin.** Every `commands/*.md` says "read
`${CLAUDE_PLUGIN_ROOT}/skills/book2anki/steps/N-name.md` and follow it". The step file
is the single description of that step. When behaviour changes, edit the step file —
adding detail to the command file is how the two drift apart.

**Docs carry the reasoning, not just the rule.** The existing prose explains *why* a
threshold or a design choice exists, usually citing a measurement from a real run
(78% of quotes came from later chapters; 35% of tool calls were the agent reading this
plugin's own source). Match that register: British spelling, no marketing tone, no
emoji, tables where there is a list of flags or factors.

**Scripts are stdlib-only except at the two ends.** `analyse.py` needs spacy /
wordfreq / cmudict; `build_deck.py` and `build_apkg.py` need genanki. Everything in
between must stay standard library — that is what keeps the day-to-day loop cheap.
Python 3.11+ throughout (`tomllib`).

Each script opens with a docstring giving its command lines and the problem it exists
to solve. Keep that up to date; it is the contract the skill reads.

## Hard rules of the pipeline (from SKILL.md)

1. **Never write the book's own sentences into `cards/`.** Quotes are pulled from the
   user's EPUB at build time, only from the chapter of first appearance. The linter
   fails a build if book text turns up in `cards/`.
2. **Call the scripts; do not reimplement them.** EPUB parsing, chapter detection,
   inflection matching, quote selection, statistics and .apkg writing are debugged.
3. **Follow `plan.tsv`; do not invent a plan.**

Two more that are easy to break:

- The card writer must not produce `Level`, `POS_IPA`, `Tags` (joined from
  `profile.json`) or `Book_Sentence`, `Stat_First`, `Stat_Freq`, `Register_Verdict`,
  `Cloze_Front`, `Cloze_Source` (computed at build). `cards_from_text.py` rejects a
  slice that sets any of them.
- No list of publishers, imprints or watermarks. When a book behaves oddly the fix is
  a rule about the *shape* of books, or an honest report of uncertainty — never a
  string matching one file.

## State model

Nothing is inferred from which files happen to exist.

- `state.log` — append-only TSV of words that have **left** the pool; available =
  profile minus this file. A word's state is its last row. `state.py --unstrike <word>`
  appends a row rather than editing.
- `plan.tsv` — the generation work order, one row per slice; `plan.py` claims rows,
  marks them done, and releases stale claims.
- `profile.json` — the pool, written once by `analyse`.

## Running the scripts

Scripts run **from the book directory** (the one holding `book.toml`), not from this
repo. When packages live in a virtualenv, go through the shim so a forgotten venv does
not read as a missing dependency:

```bash
./bin/b2a analyse --config book.toml
./bin/b2a doctor  --book .
```

`b2a` resolves the interpreter from `$BOOK2ANKI_PYTHON`, then `[tool] python` in
`book.toml`, then `$VIRTUAL_ENV`, then itself.

`scripts/check.py <dir-of-epubs>` complements the unit tests where they cannot
reach: it runs chapter detection over a shelf of real books and reports
suspicious splits and close calls. Run it after touching `book_source.py`, and
note that it is only ever as good as the shelf you point it at — a one-book shelf
tells you the book in front of you still parses and nothing about regression.

## Known doc drift

`reference/pipeline.md` and `reference/pipeline-contracts.md` predate the current
ledger in places — they mention `known.words` and `vet/<level>/batch-NN.words`, while
the code writes `state.log` and `batches/NN.words`. The script docstrings are
authoritative; fix the reference file when you touch the area.
