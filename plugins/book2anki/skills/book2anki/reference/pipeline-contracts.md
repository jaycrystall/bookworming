# Pipeline contracts

Every file format and every script's inputs and outputs, in one place.

This page exists because of a measurement: on the first real run, **35% of tool
calls were the agent reading the plugin's own source** to answer questions like
"what does emit subtract from the pool" and "how does accept parse the file".
Each of those cost a round trip and a few kilobytes of source in context, and one
of them produced a confident wrong statement to the user. None of them needed to
happen.

---

## Files in a book directory

| file | written by | format |
|---|---|---|
| `book.toml` | you, once | TOML. Blank `title`, `deck.name`, `tag_prefix` mean "take it from the epub" |
| `profile.json` | analyse | `{book, author, tokens, chapters, method, notes, matter, units[], pool[]}` |
| `profile.md` | analyse | the readable report |
| `state.log` | select, generate | append-only TSV, see below |
| `batches/NN.words` | select | one word per line, leading `+`/`-`, metadata in columns, notes after `#` |
| `batches/NN.approved` | select | TSV `word, pos, level, n, first` |
| `gen/<ch>/slice-NN.words` | process | one word per line with metadata; no marks |
| `gen/<ch>/slice-NN.quotes.json` | process | `{word: [marked sentence, …]}` |
| `plan.tsv` | process, plan | TSV `slice, words_file, quotes_file, out_file, n, chapters, status, claimed` |
| `plan.md` | plan | rendered view, rewritten on every change |
| `<slice>.txt` | the card writer | the compact card format, see `cards_from_text.py` |
| `cards/<ch>/slice-NN.py` | cards_from_text | `CARDS: list[dict]`, generated, never hand-edited |
| `verify/pending.cards` | verify | one cold card block per word |
| `verify/pending.keys.json` | verify | `{word: card_hash}` at emit time. **Not shown to the checker**, and not scratch: `--accept` needs it to tell a verdict about the text that was checked from one about text edited since. Deleting it makes every pending verdict skip |
| `verify/pending.verdicts` | the checker | `= word`, then `ok` or `<severity>  <claim>` |
| `gen/<ch>/slice-NN.verdicts.json` | verify | `{card_hash: {word, findings[], override}}` |
| `out/<prefix>.apkg` | build_deck | the deck |

## state.log

Append-only TSV: `word, state, step, batch, date, note`. It lists only words that
have **left** the pool, so available = profile minus this file. A word's state is
its **last** row.

```
(available) --vet--> offered --process--> approved --generate--> written
                                    \--> struck
                        struck --unstrike--> (available)
```

`select --emit` subtracts: words with a card in `cards/`, and every word whose
last row is `offered`, `approved`, `struck` or `written`. That is why all the
batches can be emitted before any is marked.

Words outside `[select] levels` are not in the ledger and not in the batch files.
They are not a judgement, they are the range that was asked for; widening
`levels` brings them back with no state to undo.

## Scripts

| script | in | out | needs |
|---|---|---|---|
| `analyse.py` | epub, book.toml | profile.json, profile.md | spacy, wordfreq, cmudict |
| `select.py` | profile.json, state.log | batch file / `.approved` + state rows | stdlib |
| `process.py` | state.log, profile.json, epub | gen/ tree, plan.tsv | stdlib |
| `plan.py` | plan.tsv | claimed rows, plan.md | stdlib |
| `cards_from_text.py` | `<slice>.txt`, profile.json | cards module | stdlib |
| `verify.py` | cards/, verdict store | pending.cards + pending.keys.json / verdict files | stdlib |
| `build_deck.py` | cards/, epub, book.toml | .apkg, previews | genanki |
| `check.py` | a directory of epubs | a report | stdlib |
| `book_source.py` | epub | `Unit(index, label, text, group)` | stdlib |
| `fill_quotes.py` | units, word | marked sentences | stdlib |
| `add_stats.py` | units, word | occurrences, chapters | stdlib |
| `ipa.py` | word | `/ˈtʃerɪʃ/` | cmudict |

## Order of filters in analyse

1. lemma and POS from spaCy; only NOUN, VERB, ADJ, ADV, and phrasal verbs from
   the dependency parse
2. level: the **lower** of the pos-matched and the headword entry across both
   wordlists; an everyday headword whose sense here is C1/C2 is capped at B2 and
   flagged `rare-sense`; anything in neither list falls back to a frequency band
3. flags: `config-drop`, `proper-noun`, `not-a-word`, `over-represented`,
   `review-ratio`, `review-lemma`, `matter-only`, `acronym`, `common-word`
4. mark: `-` when a high-confidence flag fires or two weaker ones do, unless the
   word is in `keep_words`; otherwise `+`
5. range: words outside `[select] levels` get `out-of-range-level` and are kept
   in profile.json but never offered

**Nothing is ever removed.** Filters only choose the mark a word arrives with.

## Fields the writer must not produce

`Word` is the join key. `Level`, `POS_IPA` and `Tags` come from the profile —
restating the level is what once silently took gap cards away from words that had
earned them. `Book_Sentence`, `Stat_First`, `Stat_Freq`, `Register_Verdict`,
`Cloze_Front` and `Cloze_Source` are computed at build. `cards_from_text.py`
rejects a slice that tries to set any of them.

## Quote selection

Restricted to the chapter where the word first appears, plus `[quotes]
look_ahead` chapters. Unrestricted search took 78% of quotes from later than that
chapter — a spoiler in the one deck meant to be read alongside the book. One
chapter rarely holds two usable sentences, which is why `count` is 1 and why
about one word in ten gets no quote and simply loses the block.

Length outranks the chapter hint inside that window: a forty-word sentence makes
a poor card whichever chapter it came from.
