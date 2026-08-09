# Open issues

GitHub issues are disabled on this repository, so this is the tracker. One entry
per open problem, newest work at the top of each severity band.

Everything here was found by running the plugin end to end over a real book on
2026-08-09. The chronological detail — measurements, tracebacks, what was tried —
is in [flashcarding.md](flashcarding.md); this file is only *what is still open
and what to do about it*. Agent-process lessons from the same run are in
[agent-postmortem.md](agent-postmortem.md).

Severity is the same scale the log uses: **P0** stops the run · **P1** wrong
result the user would not catch · **P2** wrong result the user would catch ·
**P3** friction · **P4** wording · **P5** cosmetic.

Close an entry by deleting it and saying so in the commit that fixes it.

---

## P1 — verification has low recall, and nothing measures it

`92 verified` means *one checker found nothing*, not *the cards are right*.
Measured over six passes on the same 92 cards: 14 blocking findings, then 8, 5,
2, 1, 0. Cards that passed pass 1 cleanly failed pass 2 on text that had not
changed. One card, `commander`, produced four findings across four passes, each
on a **different block** of the same card.

3.0.1 (`steps/5-verify.md`) raised the floor by specifying coverage — check every
block against every other, `ok` is a real answer, one reply block per card. That
measurably helped and does not make the pass complete.

Nothing downstream distinguishes "checked once, clean" from "checked six times,
clean". `--status`, `doctor` and `build` all report `verified`.

**Options, roughly in order of cost:**
- record *how many times* a card's current text has been checked, and let
  `--status` show it; a card verified once is not the same artefact as one
  verified three times
- run N independent checkers per batch and require agreement before recording
  clean, the way the adversarial-verify pattern works elsewhere
- have `verify.py --accept` compare the words it got back against the words it
  emitted, and fail loudly on a short reply rather than storing the subset
  (this last one is cheap and catches a real failure — see P3 below)

## P2 — `--override` cannot say "the finding is correct but unfixable here"

It is documented as *"record why a `factual` finding is wrong"*. The only
override in the whole run says the opposite: `solely` transcribes as
`/ˈsoʊəli/`, which is genuinely not General American, and the finding is right.
It is not a card defect either — `POS_IPA` is derived from CMUdict, whose only
entry is `S OW1 AH0 L IY0`.

So the file now contains a record that reads as "a checker was wrong" for a case
where the checker was right, and nothing can tell the two apart afterwards.

**Fix:** a separate `--accept-known <word> --reason` that stores a distinct kind,
or a fourth severity between `factual` and `questionable` meaning "true, blocking
is not the right response". Either way `--status` should list them separately
from overrides.

## P3 — `b2a build` does not resolve

```
$ b2a build --config book.toml
no script 'build' in .../scripts
```

The shim maps a subcommand to `<name>.py` (`bin/b2a:63`). The command is
`/book2anki:build`, the step file is `steps/6-build.md`, the skill's table says
`build` — and the script is `build_deck.py`. Every other step's name matches its
script: `analyse`, `select`, `process`, `verify`, `doctor`, `check`. This is the
one break, at the last step of the run.

The exit status was empty rather than non-zero, so a script gating on it reads
the failure as success.

**Fix:** either an alias in `bin/b2a`, or rename `build_deck.py` to `build.py`
(check the tests and `README` for references first). Make the shim exit non-zero
on an unknown subcommand either way.

## P3 — `verify.py --accept` silently stores a short reply

A checker returned 36 blocks for 40 emitted cards. `--accept` recorded 36, exited
0, and reported nothing unusual; the four unmentioned words stayed unverified and
`--status` counted the batch as progress. A dropped word is indistinguishable
from one that was never sent.

`--accept` already refuses a verdict whose card text has changed since `--emit`,
and lists those words. It has `pending.keys.json` in hand, so it knows exactly
which words it expected.

**Fix:** compare the returned word set against the emitted one and report the
difference the same way. 3.0.1 addresses the prompt side of this; the tool side
is untouched.

## P3 — `doctor` recommends an install that invalidates every verdict

`doctor` warns `pip install cmudict — without it: analyse (transcription; cards
get the part of speech alone)`. Accurate, and taking the advice mid-run put an
IPA line on all 92 cards, which changed all 92 card texts, which dropped all 92
verdict hashes. `92 verified` became `0 verified, 92 not yet` with no card edited
by anyone.

That is the documented design working as specified — a verdict is stored against
the text it was given — and it is still a trap, because nothing connects the
remedy to its cost.

**Fix:** have `doctor` say so where it can tell (cards exist and are verified),
or note it in `steps/0-doctor.md`. The general rule is worth stating once
somewhere: **any build-time field is a hidden dependency of verification.**

## P3 — no usable regression corpus for chapter detection

`check.py <shelf> --expect dev/expected.tsv` is the only invocation that reports
regression, and `dev/expected.tsv` pins **28 books that are not on this machine**:

```
? 28 book(s) in dev/expected.tsv were not scanned
no drift against dev/expected.tsv
```

`no drift` here means nothing was compared. `book_source.py` was changed this run
(the `preface` fix) with no regression signal available — only a one-book shelf
confirming that book still parses.

**Fix:** get the pinned shelf onto the machine that develops this, or regenerate
a baseline from a shelf that exists (`--write-expect`) and accept that the old
pins are unreachable. Until then, say "no regression signal" rather than "no
drift" when reporting.

## P3 — dictionary-level pronunciation errors have no correction path

CMUdict's entry for `solely` is `S OW1 AH0 L IY0`, which is wrong. `ipa.py` maps
faithfully and produces `/ˈsoʊəli/`. There is no way to correct an individual
entry, and adding one would be a one-word exception table — which this pipeline
forbids by design, for good reasons that apply to publishers and watermarks and
apply here too.

**Not obviously fixable**, and worth leaving open rather than solving badly. A
defensible option: a `[tool] ipa_overrides` file the *user* owns, empty by
default, so the exception list is not shipped opinion.

## P4 — `CLAUDE.md`'s "Known doc drift" section is itself stale

It says `reference/pipeline.md` and `reference/pipeline-contracts.md` still
mention `known.words` and `vet/<level>/batch-NN.words`. They do not — both use
the current names (`state.log`, `batches/`). The drift was fixed and the note
describing it was not.

`known.words` does still appear in `state.py` and `select.py`, but only as the
one-time migration path, which is correct and documented as such.

**Fix:** delete the section. Ready to do, needs nothing.

## P4 — two stages count different things under the same name

- `select --emit` printed `7 carry a flag` beside a file that annotates sixteen
  lines. Fixed in 3.0.0.
- `verify --accept` prints `N card(s) now block the build` per run; `--status`
  prints the cumulative total. Both correct, neither says which it is. During the
  run these read as 4, 4, 6 against 4, 8, 14.
- `build_deck` reports `15 card(s) blocked` where `--status` says `14` — the
  build counts findings, `--status` counts cards.

**Fix:** label them. "4 of these" / "14 in total", "15 finding(s) across 14
card(s)".

## P5 — verdict files only grow

`gen/<ch>/slice-NN.verdicts.json` keeps entries keyed on superseded card text
forever. Documented in `steps/5-verify.md` as harmless, and it is — nothing reads
a hash no card has. After six verification passes over 92 cards these files hold
several times the live data. A `--prune` that drops hashes matching no current
card would be a small, safe addition.

---

## Measurements worth keeping, not defects

Not bugs, but numbers that should inform any change to the generation or
verification steps. Re-measure before trusting them; they come from one book.

- **The card writer's factual error rate was ~15%** — 14 of 92 cards had a
  `factual` finding on the first pass, from three independent writer contexts
  working from the same spec. Not one bad agent.
- **Writers thin out within a slice.** Clean rates by pass-1 batch: 29/40, then
  26/40, then 4/16. `[generate] slice = 35` is documented as "what fits in one
  reply before the last few thin out"; this run says the thinning starts earlier.
- **Seven of eleven card-text defects were the card contradicting itself** — a
  Register or Word_Family line breaking the card's own examples or collocations.
  Visible without leaving the card.
- **The repair step introduces defects at its own rate** — one wrong fact
  introduced across fourteen repairs, caught only because every repair was
  re-verified.
- **A slice writer costs ~57–73k tokens and 8 tool calls**, 4.5–7.5 minutes. The
  8 calls are the brief itself plus the write, with no wandering into the
  plugin's own source — the four-path brief in `steps/4-generate.md` works.
