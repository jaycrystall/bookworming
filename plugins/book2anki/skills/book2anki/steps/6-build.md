# Step 6 — build

```bash
python3 <plugin>/scripts/build_deck.py --config book.toml --preview out/preview.html
```

Lints, pulls quotes and statistics from the EPUB, writes the `.apkg` and two
preview pages. Seconds — run it after every slice, because the linter catches a
malformed verdict or a missing example before the mistake multiplies.

| flag | effect |
|---|---|
| `--preview PATH` | also write both preview pages |
| `--no-quotes` | statistics only; for sharing a build without book text |
| `--no-cloze` | recognition cards only, no Gap deck |
| `--flat` | do not fold the lower blocks into DETAILS |
| `--strict` | refuse to build when the linter finds anything |

## What the deck looks like

Two card types, in two decks:

- **recognition** (`word → meaning`) for every card, in the main deck
- **gap in context** for C1/C2 and sense traps, in the `::Gap` subdeck

The gap subdeck is separate so its new-cards-per-day can be held at zero until
the reader has been through the recognition pass for a chapter. A gap card for a
word you have never studied is a guaranteed lapse.

The recognition card back shows word, level, register verdict, DESCRIPTION,
TRANSLATION, the book quotes, and the examples. Everything below that —
collocations, word family, synonyms, antonyms, false friends, register,
statistics — is folded into a collapsible DETAILS block, so the
routine review stays short and the reference material is one click away.

## What to report

What the linter found, by card. How many cards got a quote and which did not —
about one word in ten has no usable sentence in its own chapter, which is
expected. Any word with no occurrences at all, which usually means a typo in the
headword. Then point at the preview files rather than describing the cards.
