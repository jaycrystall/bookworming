# dev

Things used to develop the plugins in this repository. Nothing here is shipped —
`marketplace.json` installs `plugins/<name>/`, so this directory never reaches a
user's machine.

## expected.tsv

A regression baseline for book2anki's chapter detection: for each book, the
split method chosen, the number of units and their median length. Compare a run
against it with

```bash
python3 plugins/book2anki/scripts/check.py <shelf> --expect dev/expected.tsv
```

and it exits non-zero when any of those three numbers moved. Run it after
touching `scripts/book_source.py`, which is the only file whose behaviour it
describes.

**It is only meaningful against the books it was generated from.** The EPUBs
cannot be committed — copyright, and size — so what is committed is what they
produced. Anyone else pointing this file at their own shelf gets no signal: none
of the keys match, so every book of theirs reports as unpinned and all 28 of
these report as not scanned. That is the correct outcome, not a bug; the file is
one maintainer's fixture, not a shared asset.

Users who want the same guarantee over their own library build their own with
`--write-expect`, which is what the plugin's own documentation tells them to do.

The corpus is curated rather than exhaustive: 28 books that either stressed the
scorer — a suspicious split, or a close call it could not honestly separate — or
serve as a control for a structural extreme or a detection method no other entry
covers. Books that split cleanly and unremarkably are deliberately absent,
because a hundred of them exercise the same path a hundred times.

The key is the first 12 hex characters of the file's SHA-256. Identity is
content, so a book keeps its baseline across renames and folder moves, and
re-downloading one drops it out of the file visibly rather than letting it
inherit another book's numbers.

When a detection change is deliberate, regenerate with `--write-expect`, keep the
curation (do not let a full-shelf run overwrite it), and say in the commit
message which book changed and why.
