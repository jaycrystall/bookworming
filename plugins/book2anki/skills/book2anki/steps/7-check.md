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
| `--expect expected.tsv` | compare this run against the committed regression corpus; exits non-zero on drift |
| `--write-expect expected.tsv` | write the current numbers as the new golden file |

`expected.tsv` is a curated 28-book corpus, not a mirror of whatever shelf you
point `check.py` at — it keeps only books that stress the scorer (a suspicious
split, a close call, a structural extreme) or cover a detection method no other
entry does. A book your run scans that has no row in `expected.tsv` is
*unpinned*, not untested — that is the ordinary case and is reported as one
summary line, not one per book. Run `--expect` after touching `book_source.py`.

If a change to detection was deliberate, regenerate with `--write-expect`, keep
only the new or changed rows (do not let a full-shelf run overwrite the
curation), and say in the commit which book changed and why.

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
