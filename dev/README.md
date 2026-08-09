# dev

Things used to develop the plugins in this repository. Nothing here is shipped —
`marketplace.json` installs `plugins/<name>/`, so this directory never reaches a
user's machine.

## issues.md

**GitHub issues are disabled on this repository, so this file is the tracker.**
One entry per open problem: what is wrong, the evidence, why it matters, and a
concrete next step. Severities are the same P0–P5 scale used elsewhere in this
directory.

It is committed, unlike everything else here, precisely because an uncommitted
list of known problems is how known problems are lost. Close an entry by deleting
it in the commit that fixes it — a tracker whose entries are only ever added to
stops being read.

It is deliberately not a log. The chronological account of a problem — what was
measured, what was tried, what the traceback said — belongs in a work log; this
file holds only what is still open.

## Work logs

Uncommitted, one per substantial session, and excluded by `.gitignore`. They
record what went wrong while doing the work and are written as it happens rather
than reconstructed afterwards, which is the only way the reasoning survives.

`flashcarding.md` is the current one: an end-to-end run of book2anki over a real
book, every defect graded P0–P5 with the measurement that produced it.
`agent-postmortem.md` is its companion, covering the process failures of the
agent doing the work rather than the plugin's own — missed commands, wrong claims
shipped, and what that says about writing rules files and harnesses.

They stay out of the repository because they are long, specific to one person's
shelf and one session, and because their value is in being written freely. What
survives from them belongs in `issues.md`, a commit message, or the docs.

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

**It is only meaningful against the books it was generated from**, so it is not
committed — `.gitignore` excludes it. Anyone else pointing this file at their own
shelf gets no signal: none of the keys match, so every book of theirs reports as
unpinned and all of these report as not scanned. Keeping it out of the repository
also keeps one person's reading list out of a public one.

The cost of that choice is worth naming: because the file is not versioned, git
history holds no record of what the numbers used to be, and nobody but its owner
can reproduce a comparison. When a change to `book_source.py` moves the
baseline, the commit message is the only place that will ever say so — write it
there, naming which book changed and how.

If this ever needs to be a shared asset, the answer is not to commit this file
but to build one from public-domain books, which any contributor could regenerate
for themselves.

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
