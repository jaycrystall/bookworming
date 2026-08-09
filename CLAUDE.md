# CLAUDE.md

## What this repo is

A Claude Code **plugin marketplace** (`bookworming`), currently shipping one
plugin: `book2anki`. There is no app to run. The deliverable is markdown
(commands, skills, steps, reference) plus a set of Python scripts that the skill
drives.

**There is a test suite** — 66 tests, stdlib-only, so they run without the
virtualenv. See *Before you ship* below; it is the first thing on this page for a
reason.

```
.claude-plugin/marketplace.json    marketplace manifest — lists plugins + versions
plugins/book2anki/
├── .claude-plugin/plugin.json     plugin manifest
├── commands/*.md                  slash commands — deliberately thin
├── skills/book2anki/
│   ├── SKILL.md                   workflow + the four rules
│   ├── steps/*.md                 one file per pipeline step
│   └── reference/*.md             card spec, writing standards, pipeline contracts
├── scripts/*.py                   the pipeline (~3.2k lines)
├── scripts/data/                  bundled CEFR wordlists (CC BY-SA 4.0, see NOTICE)
├── templates/                     book.toml, example card module
├── tests/                         66 unit tests — run them, see below
└── bin/b2a                        interpreter shim
dev/                               not shipped: chapter-detection baseline, work logs
.github/workflows/tests.yml        the suite on 3.11-3.14, with and without genanki
```

## Before you ship

Copy-pasteable, in order. Nothing here is optional, and none of it takes longer
than it takes to read.

**Any change under `plugins/`:**

```bash
cd plugins/book2anki && python3 -m unittest discover -s tests -t tests
```

Stdlib-only, so a bare `python3` works — but read the tail: **5 tests skip when
genanki is absent** and the run still says `OK`. Use the interpreter that has it
before you claim the suite is green. This is why CI runs the matrix twice.

**After touching `scripts/book_source.py`** — chapter detection is the one thing
with a real regression baseline:

```bash
python3 plugins/book2anki/scripts/check.py <shelf> --expect dev/expected.tsv
```

Non-zero when a pinned book's method, unit count or median length moves. Without
`--expect` it only reports suspicious splits and tells you nothing about
regression. `dev/expected.tsv` is untracked and pins one person's shelf, so on
another machine expect "not scanned" for every entry — say so rather than
reporting a clean run.

**Cutting a release**, on top of the above:

```bash
claude plugin validate .
claude plugin tag plugins/<name> --push       # refuses on a dirty tree
```

- the CHANGELOG entry goes in the **same commit** as the version bump, never
  afterwards — see README for why, and note that the recovery is a force-pushed
  tag
- `version` is declared in **two** places, `plugins/book2anki/.claude-plugin/plugin.json`
  and the entry in `.claude-plugin/marketplace.json`. Claude Code reads
  `plugin.json` first, so bump both together or users keep the cached copy
- decide the version once, against the finished diff — README's table says what
  counts as major, and the third row is the one that needs care

**Do not take this file's word for what does not exist.** Everything above is
here because a claim in this file that something was absent turned out to be
false, and the check it disabled went unrun through a whole release. `ls` is
cheap; a rules file is only as fresh as its last edit.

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
reach: chapter detection is judged against real books, not fixtures. It is only
ever as good as the shelf you point it at. The invocation that gives a regression
signal — with `--expect` — is in *Before you ship*; `dev/README.md` explains the
baseline.

## When docs and code disagree

**The script docstrings are authoritative.** Each opens with its command lines
and the problem it exists to solve; that is the contract the skill reads, so keep
it current and fix the reference file when you touch the area.

`known.words` still appears in `state.py` and `select.py`. That is not drift —
it is the one-time migration from the old flat list, and it is documented as
such.
