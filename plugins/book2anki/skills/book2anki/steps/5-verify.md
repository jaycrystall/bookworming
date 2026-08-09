# Step 5 — verify

```bash
python3 <plugin>/scripts/verify.py --config book.toml --emit 40
```

Writes `verify/pending.cards`: finished cards, shown cold. Read that file and
reply into `verify/pending.verdicts`, then:

```bash
python3 <plugin>/scripts/verify.py --config book.toml --accept verify/pending.verdicts
```

`--accept` only stores a verdict when the card is still exactly the text that
was emitted — it compares against a companion file `--emit` wrote alongside
`pending.cards`. A verdict for a word that was edited since `--emit` (or that
was never emitted at all) is **not** stored: it is skipped, listed by word,
and `--accept` exits non-zero if anything was skipped. Fix or re-emit those
words and run `--accept` again; nothing else needs redoing.

| flag | effect |
|---|---|
| `--status` | how many cards are verified, unverified, and blocking, with each blocking word and its claim |
| `--override <word> --reason "..."` | record why a `factual` finding is wrong and let the build proceed. Only clears a blocking finding for the card's **current** text — editing the card afterwards drops the override, since it is stored under the same hash as the verdict it excuses |

`--status` is also what `build` and `doctor` point you at when a card is
blocking: `verify.py --config book.toml --status`. It always exits 0, even with
cards blocking — read its output rather than its exit code. The commands that
fail on a block are `build` and `doctor`, so those are the ones a script or a
hook should gate on.

`verify/pending.keys.json` records which text was sent for checking. It is not
scratch: without it `--accept` cannot tell a verdict about the text the checker
read from one about text edited since, and every pending verdict is skipped
rather than guessed onto whatever is current. Leave it alone until the batch is
accepted, and re-emit if it is lost.

Verdict files only grow. A record keyed on a superseded version of a card is
never pruned, so a heavily-edited book accumulates dead entries in
`gen/<ch>/slice-NN.verdicts.json`. They are harmless — nothing reads a hash no
card has any more — but the files are not as small as they look.

## What you are doing

Checking whether each card is **true**. You are not its author, and you must not
behave like one: do not rewrite anything, do not suggest better phrasing, do not
comment on how a definition reads. The deck teaches words the reader does not
know, which is exactly the condition under which they cannot catch a card that
is wrong. You are the only reader who will ever see it who could.

You are shown the headword and the card. You are not shown the profile, the
sentence from the book, or the writing standards — deliberately. A checker
holding the style guide reports style, and style disagreements are numerous
enough to bury the few factual ones that justify this pass.

## The reply format

One block per word, in the order given:

```
= fret
ok

= notion
factual  The register block says the transitive form is dated since about 1900; current corpora show ordinary transitive use throughout the twentieth century.
questionable  'stew' is listed as a synonym without the distinction note the other entries carry.
```

`ok` when you find nothing. Otherwise one line per finding, opening with exactly
one of the severities below — the whole finding on that one line, however long;
`verify.py` reads every non-blank line as either a new word marker or a new
finding, so a wrapped or indented continuation is parsed as a malformed finding,
not as more text of the one above it:

| severity | means | effect |
|---|---|---|
| `factual` | something in the card is false | **blocks the build** |
| `questionable` | you doubt it and cannot settle it | recorded, does not block |
| `stylistic` | it reads poorly but is true | recorded, does not block |

## The bar for `factual`

Name what is false and why. "The definition seems off" is not a finding — it
cannot be acted on and it stops a build. If you cannot state the claim, the
severity is `questionable`.

Be especially careful before calling a definition wrong: you cannot see the
book, and a card may correctly define the secondary sense the novel uses while
looking wrong against the primary one. If that is a live possibility, say so in
a `questionable` line rather than blocking on it.

## What to report

How many cards you read, how many were clean, and every `factual` finding with
its word. Say plainly if a run produced no factual findings — that is the
expected result, not a failure to look.
