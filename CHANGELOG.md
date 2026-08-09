# Changelog

Notable changes to the plugins in this marketplace. Dates are release dates;
versions follow the plugin's own `plugin.json`.

## book2anki 3.0.1 — 2026-08-09

### Fixed

- **`steps/5-verify.md` now says how much of a card to look at.** It specified
  the bar for a `factual` finding in detail and said nothing about coverage, and
  coverage is the half that went wrong. Three things are now stated: reply with
  a block for every card including the clean ones, because a word left
  unmentioned is stored as nothing and counted as progress; read the whole card
  and check every block against every other, because the commonest real defect
  is a card contradicting itself; and `ok` is a real answer, so do not
  manufacture a finding or stop at the first suspect line. Measured on the run
  that prompted this: one checker returned 36 blocks for 40 cards with nothing
  reporting the shortfall, and one card produced four findings across four
  passes, each on a different block, before coming back clean when a checker was
  finally asked for all of it at once. The step also asks for the block count in
  the report, so a short reply is visible when it happens rather than three
  steps later.
- The 3.0.0 note below overstated the `doctor` addition: `tests/test_docs.py`
  did already compare `DEFAULTS` against `templates/book.toml`. Corrected in
  place — it compared values, not which keys exist.

## book2anki 3.0.0 — 2026-08-09

Found by running the plugin end to end over a real book, profile through to a
built `.apkg`. Every defect below produced a plausible wrong answer rather than
an error, which is why none had been noticed.

### Changed

- **Transcription is General American throughout.** `ipa.py` had been mixing
  British vowels (`OW -> əʊ`, `IY -> iː`) with rhotic American ones
  (`ER -> ɜr`), which is not a transcription of any accent. CMUdict is an
  American dictionary, so American is the reading that needs no vowel
  re-derived. Every card carrying a long or r-coloured vowel changes.
- **A preface no longer takes a chapter number**, so books with one renumber.
  A `state.log` written before this release refers to the old numbering; re-run
  `analyse`.
- `[phrasal] level` is new, defaulting to C1. Phrasal verbs used to be C1 with
  no way to say otherwise, and because `[cloze] levels` reads the level, every
  phrasal also earned a gap card.

### Fixed

- **`MATTER_TERMS` had no `preface`** — it has `foreword`, `author's note` and
  `praise` — while `split_matter`'s own docstring names the preface as the case
  it exists for. The preface took chapter 1 and everything shifted. Numbered
  chapters hid it, because `display_number` re-reads the number from the label;
  a book with *named* chapters would have had every card off by one with nothing
  on the card to show it.
- **`select` measured quote availability against the whole book** while the
  build may only quote the chapter of first appearance — `fill_quotes.pick`'s
  hints break ties, they do not restrict. The vetting file said one word had no
  usable quote where `process` then found nine. The error is largest on a first
  batch drawn from a short opening chapter, which is the first sitting a new
  reader ever does.
- **A plain hyphen cost 57 of 92 cards their register chip.** `build_apkg` split
  the Register field on an em dash or `--` only. Three independent writers on
  one book produced a mix of all three separators, so the standard asking for
  ` — ` is not something a writer reliably delivers; the dash is now forgiven
  and the four verdict words are still what is checked.
- **Stress was placed without asking whether the result can begin a syllable.**
  Walking back over every consonant gave `/wɪˈðdrɔəl/` and `/vɑləˈntɪr/`, onsets
  English does not have. Only clusters permitted word-initially are pulled
  across now.
- **R-coloured vowels were one symbol and had to be two.** In `exploration` the
  `/r/` is the onset of the stressed syllable and could not join it, giving
  `/ɛksplərˈeɪʃən/`.
- **CMUdict's trailing `0` means "unstressed", not "reduced".** `AA0`, `AE0`,
  `EH0`, `AO0`, `OW0` and `UH0` were all mapped to schwa, which is what turned
  `audacity` into `/əˈdæsəti/`. Only `AH0` is CMUdict's schwa.
- **`--preview` raised `KeyError: 'Book_Ref'`** on any deck whose cards omit the
  optional `ref` field: `preview.py` admits three ways into the block and then
  assumes the third. It failed *after* writing the `.apkg`, so the artefact was
  there and the command still exited non-zero.

### Added

- **`doctor` checks that the two places every default is declared agree on which
  options exist** — `DEFAULTS` in `analyse.py` and `templates/book.toml`.
  `tests/test_docs.py` already compared the two, but only the *values* of keys
  both declare; a key present in one and absent from the other was invisible to
  it, which is how `quotes.look_ahead` came to be documented but undeclared.
  Options the template ships commented out count as documented.
- The vetting file marks every phrasal verb `level-assumed`. No bundled wordlist
  carries phrasal verbs, so their level is neither looked up nor estimated, and
  it was the only level in the file that looked confirmed.
- `select --emit` reports how many words carry a level no wordlist confirms, and
  counts words with no quote *in their own chapter*. It used to print the flag
  count beside a file that annotates sixteen lines and say `7`.

## book2anki 2.1.1 — 2026-08-09

### Fixed

- **A damaged verdict store now stops the build with a message that names it**,
  rather than a traceback out of `build_deck`. The important half of this is what
  it deliberately does *not* do: a parse failure is never read as "no verdicts
  here". That repair looks tidy and is the dangerous one — `blocking()` would
  find nothing, and a card a checker had called false would ship as though it had
  passed. A test pins the distinction, and fails if the error is ever swallowed.
- `verify.py` catches the same class of damage on every subcommand, so `--status`
  and `--override` report it too instead of only `--accept`.

## book2anki 2.1.0 — 2026-08-09

The first version published from this repository. 2.0.0 describes the plugin as
it stood before the repository existed and was never distributed, so everything
below is what a first-time reader is getting rather than an upgrade path.

### Added

- **A verification stage.** `/book2anki:verify` shows an independent checker each
  finished card *cold* — the headword and the card, with no profile, no sentence
  from the book and no writing standards. It replies with findings labelled
  `factual`, `questionable` or `stylistic`. The card writer is the worst judge of
  its own work, and a checker holding the style guide reports style, which is
  numerous enough to bury the few factual findings that justify the pass.
- **A build that refuses.** `build` will not compile while a `factual` finding
  stands against a card's current text. Unverified cards deliberately do not
  block; `verify.py --status` and `doctor` are what surface those.
- **Verdicts keyed by card content.** Each version of a card is checked once, and
  an override is stored under the same key as the finding it excuses — so
  excusing one version never quietly excuses the next.
- **A regression check for chapter detection.** `check.py --write-expect` records
  what a run found; `--expect` compares a later run and exits non-zero on drift.
  Nothing is shipped to compare against: a baseline only describes the exact
  books it came from.
- **A test suite**, where there was none. Standard library only; it runs without
  the deck writer installed. See the plugin README.

### Fixed

- **`build` did not work at all.** `scripts/select.py` shadowed the standard
  library's `select`, which `genanki` reaches through `cached_property`,
  `asyncio`, `socket` and `selectors`, so the documented build command died with
  `AttributeError: module 'select' has no attribute 'select'` in any environment
  whose genanki pulls that chain. Every entry point now drops its own directory
  from `sys.path`, which closes the whole class rather than the one filename.
- **The vetting batch default was 300, not the documented 100.** The template had
  been corrected; the constant that actually governs had not. `[quotes] count`
  was split the same way — 2 in code against a documented 1 — and both now match
  the value whose reasoning is written down.
- **Reference documentation described files the code does not write** — a
  `known.words` and a `vet/<level>/` path that had not existed for some time.
  These pages exist to be trusted without checking the source, so being stale was
  worse than being absent.

### Changed

- Every user-facing file now states that the deck is **English source text with
  Russian translations**. It always was — the field names and the script check
  enforce it — but nothing said so before installing.
- Pipeline steps renumbered to make room for `verify` between `generate` and
  `build`: `5-build` → `6-build`, `6-check` → `7-check`.
- The marketplace is now `bookworming`, not `jaycrystall-plugins`.
