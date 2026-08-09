# Card spec

A card is a plain `dict` in a `cards/*.py` module. The module exposes
`CARDS: list[dict]`. Only the authored fields go in the file; the computed ones
are filled by `build_deck.py` at build time and must not be written by hand.

## Authored fields

| field | type | notes |
|---|---|---|
| `Word` | str | the headword; **this is the card's identity** — see below |
| `Definition_EN` | str | learner-dictionary style; `(1) … (2) …` renders as a numbered list |
| `Translation_RU` | str | 2–3 variants, the book's sense first |
| `Book_Ref` | str | one line, ≤20 words, caption under the quote; optional. Nothing parses it |
| `Examples` | list[str] | 3 sentences, yours, not the book's |
| `Collocations` | str | ` · `-separated |
| `Word_Family` | str | derived forms, with notes on dead ends and homographs |
| `Synonyms` | str | with distinction notes in parentheses |
| `Antonyms` | str | may say there is no true opposite |
| `False_Friends` | str | optional — fires on roughly 8% of words |
| `Register` | str | **must start with one of four verdicts**, see writing-standards |
| ~~`Tags`~~ | str | joined from the profile; not a note-type field — genanki takes them as the note's real tags. Any `*::chNN` tag is replaced at build |
| `Cloze_On` | str | optional override; otherwise derived from `[cloze]` in book.toml |

## Computed at build time — never write these

| field | source |
|---|---|
| `Book_Sentence`, `Book_Sentence_2` | `fill_quotes.pick()` against the user's EPUB, restricted to the chapter of first appearance so the deck cannot spoil the book. `[quotes] count` is 1 by default because one chapter rarely holds two usable sentences |
| `Stat_First`, `Stat_Freq` | `add_stats.scan()` |
| `Register_Verdict` | parsed from the first words of `Register` |
| `Cloze_On` | derived from `[cloze]` in book.toml unless set by hand |
| `Cloze_Front`, `Cloze_Source` | derived from the quote, or from `Examples[0]` |
| `POS_IPA` | `ipa.pos_ipa()` — part of speech from the profile, transcription from CMUdict |
| `Level` | the profile's level, verbatim. **Never rewritten by the writer**, which is what kept the gap cards deterministic |
| `Tags` | `cefr::`, `pos::` and any `rare-sense` flag, joined from the profile |

Setting `Book_Sentence` in a card module is a lint error. Book text belongs in
the reader's own EPUB, not in the deck source.

## Identity and re-import

Note GUIDs are `guid_for(tag_prefix, word.lower())` — derived from the headword
alone, not from the field contents. This is deliberate: editing a definition and
rebuilding then *updates* the existing note in Anki and keeps its review
history. genanki's default (hashing every field) would create a duplicate and
orphan the original.

The consequence: **never change the `Word` of a card that is already in the
user's collection.** Delete and re-add instead, and tell them why.

## Example

```python
CARDS = [
dict(Word="fret", POS_IPA="verb · /fret/", Level="C1",
 Definition_EN="To worry continuously about small things, turning the worry over "
               "in your mind instead of acting on it.",
 Translation_RU="беспокоиться по мелочам, изводить себя, дёргаться",
 Book_Ref="Ch. 12, 19 and 21 — a character has been fretting for three days; later "
          "the dated transitive form, 'don't let it fret you'.",
 Examples=["Stop fretting about the code review — it will land tomorrow.",
           "She fretted over every comma in the contract for a week.",
           "Don't let the raw numbers fret you; the trend is what matters."],
 Collocations="fret about / over sth · quit fretting · don't let it fret you (dated)",
 Word_Family="fretful (adj — restless and complaining, most often of a baby) · "
             "fretfully · fretting (n). Not related: a fret (n) = the ridge on a guitar neck.",
 Synonyms="worry · fuss · stew (informal) · agonize (stronger) · brood (darker, more inward)",
 Antonyms="relax · rest easy · take it in one's stride · shrug sth off",
 Register="Mixed — the intransitive verb is safe and warm-informal. The transitive "
          "form, 'don't let it fret you', is recognition only: dated since about 1900.",
 Tags="pos::verb"),
]
```
