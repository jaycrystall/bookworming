# Bookworming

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

## Licence

Plugin code is MIT — see [LICENSE](LICENSE). book2anki bundles CEFR wordlists
under CC BY-SA 4.0 which keep their own terms; see
[plugins/book2anki/NOTICE](plugins/book2anki/NOTICE).

## Releasing

`version` is declared in both `plugin.json` and the marketplace entry. Claude
Code reads `plugin.json` first, so bump both together on every release or users
keep the cached copy.

```
claude plugin validate .
```
