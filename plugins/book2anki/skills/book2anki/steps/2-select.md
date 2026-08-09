# Step 2 — select

```bash
python3 <plugin>/scripts/select.py --config book.toml --emit          # next batch
python3 <plugin>/scripts/select.py --config book.toml --accept <file> # read it back
```

`--emit` with no number uses `[select] batch`. Emitting records every word as
`offered` in `state.log`, so all the batches can be emitted before any is
marked — the vetting becomes one sitting rather than an interruption between
every generation run.

**Nothing is ever removed from the pool.** Filters only set the mark a word
arrives with: `+` proposed, `-` pre-struck with the reason printed on the line,
gathered in their own block at the end of the file. Words outside `[select]
levels` are a different matter — those are the range the user chose, not a
judgement, and widening `levels` brings them back.

You may recommend strikes when a flagged word is clearly junk (a lemmatiser
artefact like `clothe` for *clothes*, a truncation like `clich` from a mangled
`cliché`), but say why and leave the decision with them.

Watch the `rare-sense` flag when writing cards. It marks a word whose headword
is everyday English and whose level was capped at B2 because only the sense
used in this book is advanced — `cast`, `drive`, `wing`, `strike`. The
definition must lead with that sense, and the synonyms must not imply the
common one is what is being taught.

#

## What to report

The file path and the marking convention. What is in the batch: chapter range,
split by level, how many carry a flag, how many arrive pre-struck in the block
at the end. Then walk the flagged lines and give your own read on each —
recommend, never decide.
