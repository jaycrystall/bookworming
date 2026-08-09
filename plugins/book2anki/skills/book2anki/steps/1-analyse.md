# Step 1 — analyse

```bash
python3 <plugin>/scripts/analyse.py --config book.toml
```

The only step that needs spaCy, wordfreq, `en_core_web_sm` and cmudict. Offer to
install them if an import fails; everything downstream is stdlib plus genanki.

If the book has no `book.toml`, copy `templates/book.toml`. Leave `title`,
`deck.name` and `tag_prefix` blank — the epub knows its own name and analyse
prints what it found.

```bash
python3 scripts/analyse.py --config book.toml
```

Needs `spacy`, `wordfreq` and `en_core_web_sm`; offer to install them if the
import fails. Writes `profile.json` plus `profile.md`. Read the report to the
user: pool size, split by level, how much of each level is confirmed by a real
wordlist rather than estimated from frequency, and the new-words-per-chapter
curve. The confirmation rate matters — a level that is mostly estimated needs
closer reading during select.

## Chapter structure is discovered, never assumed

Books disagree about everything. A chapter may be headed "Chapter 12", "XII",
"Twelve", "Глава 3", "The Gift of the Magi", or nothing at all; many EPUBs
carry a table of contents that is empty or lists only the title. So
`book_source.py` matches on structure, not on words. It builds a candidate
split from every heading level, from the declared table of contents and from
the spine, then **scores each one on the units it actually produces** — median
size, dispersion, fragmentation, coverage, and whether that heading level has
enough instances to be credible as the chapter level. The winner is used. A
regex in `book.toml` overrides the lot; a book with no structure at all becomes
a single unit.

Apparatus pages — contents, copyright, acknowledgements, advance praise — are
split off into `book.matter`. They keep their text, so their words still count
towards the vocabulary pool and anything found only there is flagged
`matter-only`, but they never take a chapter number: one stray copyright page
at the front puts every FIRST APPEARANCE after it off by one.

Two consequences worth holding on to. A unit's position is its **index**,
assigned at load; nothing parses a number out of a heading, because named
chapters have none. And when detection falls through to `single`, the deck
still builds — only the per-chapter statistics stop meaning anything, so say so
plainly rather than letting the user discover it in the cards.

The tier that was used is reported by every command. Repeat it to the user on
`analyse`: it tells them how far to trust FIRST APPEARANCE and the chapter tags.

## What to report

Pool size, the split by level, how much of each level is confirmed by a real
wordlist rather than estimated from frequency, and the new-words-per-chapter
curve. Then the scale of the work in pipeline units — batches and slices — so
the reader can judge the size of what they are starting.

Say which detection tier won and repeat any close call verbatim: it tells them
how far to trust FIRST APPEARANCE and the chapter tags.
