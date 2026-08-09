# Step 6 — check

```bash
python3 <plugin>/scripts/check.py <directory of epubs>
```

Builds no deck and needs no spaCy: it only asks how well chapters were found.
Run it on books the plugin has never seen — that is the only honest way to find
its blind spots, since the detector carries no knowledge of any particular book,
publisher or shop.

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
