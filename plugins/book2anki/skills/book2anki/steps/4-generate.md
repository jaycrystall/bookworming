# Step 4 — generate (the dispatcher)

**You do not write cards here.** Reading finished cards into this context is what
filled the window on the first real run and stopped the book being finishable —
and the cards are of no use to the next slice anyway.

```bash
python3 <plugin>/scripts/plan.py --claim <N>      # N from [generate] parallel
```

That prints the next rows and marks them `wip`. For each row, launch a separate
agent whose entire brief is:

- `steps/generate-slice.md`
- `reference/card-spec.md`, `reference/writing-standards.md`
- the row's `.words` file and its `.quotes.json`

Rows are independent by construction — each writes its own file and reads no
other — so claimed rows may run in parallel. Keep to `[generate] parallel`; the
limit exists to stay inside a usage window, not for tidiness.

As each child returns:

```bash
python3 <plugin>/scripts/plan.py --done <slice>      # refuses if the file is absent
python3 <plugin>/scripts/plan.py --release <slice>   # if the child failed
```

Then stop. Do not claim again on your own: a fresh session is cheaper and more
accurate than this one after a few slices, and everything needed to resume is in
the plan. `plan.py --release-stale 90` picks up anything a crash left claimed.

## What to report

Only what each child reported, plus how many rows remain. Do not summarise the
vocabulary or quote the cards back.
