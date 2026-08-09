# Step 3 — process

```bash
python3 <plugin>/scripts/process.py --config book.toml
```

The seam between the two halves, and it re-groups on purpose. Vetting is filed
by **level**, because a hundred words of one level is one decision repeated and
goes fast. Generation is filed by **chapter**, because the deck exists to let the
book be read in order.

While it has every approved word in hand it also does the work that otherwise
leaks into the generation loop: it picks each quote once, in bulk, and writes the
plan. After it runs a card writer needs nothing but its own slice — no EPUB, no
profile, no other slice.

Idempotent. Run it after every vetting batch; words that already have a card are
skipped and existing slices are untouched, so it only appends to the plan.

## What it writes

```
gen/<chapters>/slice-NN.words        the words with level, POS, frequency, flags
gen/<chapters>/slice-NN.quotes.json  one quote per word, already chosen
plan.tsv                             the work order, one row per slice
plan.md                              the same table for a human
```

## What to report

How many words were approved, how many already had cards, how many were planned.
How many slices the plan now holds and how many are new. How many words have no
usable quote in their own chapter — those cards simply lose the book block, which
is expected rather than an error.

Then stop. Generation wants a fresh context.
