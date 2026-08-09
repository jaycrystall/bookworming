# Step 7 — check

```bash
python3 <plugin>/scripts/check.py <directory of epubs>
```

Builds no deck and needs no spaCy: it only asks how well chapters were found.
Run it on books the plugin has never seen — that is the only honest way to find
its blind spots, since the detector carries no knowledge of any particular book,
publisher or shop.

| flag | effect |
|---|---|
| `--write-expect <file>` | record what this run found — method, unit count, median length per book |
| `--expect <file>` | compare this run against a file written earlier; exits non-zero on drift |

The plugin ships no such file, and could not usefully ship one: a baseline is
only meaningful against the exact books it was generated from, and the books are
the reader's own. Detection changes when the plugin is upgraded, so the pair is
worth suggesting to anyone who wants to notice that on their own library —
`--write-expect` once now, `--expect` after the next upgrade.

The key is a hash of the file's content, so a book keeps its baseline across
renames and folder moves. A scanned book with no row is *unpinned*, not
untested; that is ordinary, and it is reported as one summary line rather than
one per book.

Keep such a file small and deliberate. A hundred books that split cleanly
exercise the same path a hundred times; the ones worth recording are those the
report already flagged — a suspicious split, a close call, a structural extreme.

(Development of the detector uses a baseline at `dev/expected.tsv`, which is
neither installed nor committed — it describes one particular library and would
say nothing about another.)

## What to report

How many parsed, how many look suspicious, how many failed. For each suspicious
book, what is wrong with the split and which lever helps: `min_unit_words` when
a heading level marks subsections, `method` to force a tier, `chapter_pattern`
when the structure only exists in the running text.

For each close call, show what both candidate splits would look like. The scorer
has already admitted it cannot separate them, so do not decide for the user.

A book that comes out as `single` still builds a working deck; it only loses the
per-chapter statistics. Say that rather than calling it a failure.

If several unseen books fail the same way, that is a defect in the detector
rather than in those books. Describe the pattern; do not paper over it by adding
that book's wording to a list.
