# Bookworming

[![tests](https://github.com/jaycrystall/bookworming/actions/workflows/tests.yml/badge.svg)](https://github.com/jaycrystall/bookworming/actions/workflows/tests.yml)

A Claude Code plugin marketplace for reading a book and learning its language at
the same time.

```
/plugin marketplace add jaycrystall/bookworming
```

## Plugins

### [book2anki](plugins/book2anki) — `/plugin install book2anki@bookworming`

Turns a book you are reading into a graded Anki vocabulary deck, for English
source text with Russian translations. Profiles the EPUB against CEFR
wordlists, walks you through vetting the word list, writes rich cards, and
compiles the `.apkg` — with the book's own quotes pulled from your copy at
build time rather than stored in the deck source.

See the [plugin README](plugins/book2anki/README.md) for installation, the
nine commands, and what the cards look like.

## Where this is going

[ROADMAP.md](ROADMAP.md) — what is planned, and what is knowingly wrong with the
current release. Four directions: a page for browsing and choosing words,
configurable cards, any translation language, and any source language. The order
is deliberate; two of them change the Anki note type.

## Licence

Plugin code is MIT — see [LICENSE](LICENSE). book2anki bundles CEFR wordlists
under CC BY-SA 4.0 which keep their own terms; see
[plugins/book2anki/NOTICE](plugins/book2anki/NOTICE).

## Development

```
cd plugins/book2anki && python3 -m unittest discover -s tests -t tests -v
claude plugin validate .
```

The `-t tests` is required — the tests import their helper as a bare `_util`.
Standard library only; on an interpreter without `genanki` a few cases skip and
say which package is missing, which is correct rather than a failure. See the
[plugin README](plugins/book2anki/README.md#development) for what is covered and
what is deliberately left to a golden file instead.

## Releasing

Each plugin carries its own version; they are not released together. `version`
is declared in both the plugin's `plugin.json` and its marketplace entry, and
Claude Code reads `plugin.json` first — so bump the two together or users keep
the cached copy. A test in the suite fails when they disagree.

### Choosing the number

Semver, read against what a *user of the plugin* experiences rather than against
any Python signature — nothing here is imported as a library.

| | when |
|---|---|
| **patch** | a fix. Behaviour a user was already promised, now actually delivered — including a clearer failure where there was a traceback |
| **minor** | something a user can now do that they could not: a new command, a new flag, a new block on the card |
| **major** | anything that changes what an existing book directory produces without its owner asking for it |

The third row is the one that needs care, and it has a genuine exception.
**Bringing the code into line with behaviour the documentation already described
is a fix, not a break.** book2anki 2.1.0 changed two shipped defaults —
`[select] batch` from 300 to 100 and `[quotes] count` from 2 to 1 — and both were
patches in spirit, because the template had always shipped the documented values
with their reasoning attached and it was the constants in code that disagreed.
Had the documented contract been 300, the same edit would have been a major.

Two things in book2anki are more load-bearing than they look, and changing either
is a major:

- **Anki note fields.** `Definition_EN`, `Translation_RU` and the rest are matched
  by ordinal when a deck is re-imported. Renaming or reordering one rewrites every
  existing note in a reader's collection.
- **The note guid**, `guid_for(tag_prefix, word)`. Note identity is the headword,
  which is what lets a rebuilt deck update notes instead of duplicating them.
  Change how it is derived and every reader's review history detaches.

### Cutting a release

```
cd plugins/book2anki && python3 -m unittest discover -s tests -t tests
claude plugin validate .
claude plugin tag plugins/<name> --push
```

`claude plugin tag` builds a `<name>--v<version>` tag, refuses on a dirty working
tree, and checks the two declared versions agree before it writes anything. The
plugin name is in the tag because a bare `v2.1.1` stops being unambiguous the
moment this marketplace holds a second plugin.

Add the entry to [CHANGELOG.md](CHANGELOG.md) in the same commit as the bump, not
afterwards — a changelog written from `git log` a week later records what changed
and loses why.
