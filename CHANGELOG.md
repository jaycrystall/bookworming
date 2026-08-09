# Changelog

Notable changes to the plugins in this marketplace. Dates are release dates;
versions follow the plugin's own `plugin.json`.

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
