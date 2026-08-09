# Roadmap

Where book2anki is going, and what is knowingly wrong with it today. Kept in the
repository rather than in someone's head, because the first version of this list
lived in a scratch directory and was deleted with it.

---

## Known limitations

Verified against the code at 2.1.1, not recalled. Ordered by what they cost.

### Design limits — stated, not fixable by code

**The checker is trusted absolutely.** Nothing distinguishes a verdicts file
written after reading every card from `= word` / `ok` repeated forty times.
`--accept` records both identically, and afterwards `--status` and `doctor` will
each report every card as checked. Verification raises the cost of shipping a
false card; it does not make it impossible, and the deck still teaches words its
reader cannot check. `SKILL.md` says so where an agent will read it.

**Nothing enforces that verification ran.** Deliberate — unverified cards do not
block the build, because a gate on "have you checked everything" would be a gate
on finishing at all. `verify --status` and `doctor` are what surface the gap.

**`verify --status` always exits 0**, even with cards blocking. It reads like the
natural thing for a hook or CI to gate on, and it is not; `build` and `doctor`
are. Fixable, but changing an exit code is a compatibility question, so it waits
for a release that has other reasons to be a major.

### Real, worth fixing when the area is next open

**`COMPUTED` is a hand-copied literal.** Nothing keeps it aligned with what
`build_apkg` actually computes. The exposure is smaller than it looks: `gate()`
runs before `enrich()`, and `verify` loads cards straight from their modules, so
a computed field never reaches `card_hash` in the first place. Correctness rests
on that ordering; the list is belt-and-braces. Still, a field added to
`build_apkg` and forgotten here would leave the two silently disagreeing about
what a card *is*.

**Verdict stores only grow.** A record keyed on a superseded version of a card is
never pruned, so a heavily-edited book accumulates dead entries in
`gen/<ch>/slice-NN.verdicts.json`. Nothing reads a hash no card has any more, so
the cost is size and puzzlement, not correctness.

**The test suite ships to users.** `plugins/book2anki/tests/` is about 25 KB of
development material installed on every machine that adds the plugin. It cannot
simply move: `tests/_util.py` locates the plugin as a fixed `../..`, and the
documented way to run the suite depends on that layout. The fix is to make the
helper search upward for `.claude-plugin/plugin.json` instead, after which the
directory is free to live anywhere.

**`dev/expected.tsv` is not versioned.** Chapter detection's baseline lives on one
machine and is excluded from git, so there is no history of what the numbers used
to be, no backup, and nobody else can reproduce a comparison. That was the right
trade — the file describes one particular shelf and would publish a reading list
— but it means a lost file is a lost baseline. A corpus built from public-domain
books would remove the trade entirely.

### Cosmetic

- `verify --status` reads each slice's store up to three times per card.
- `doctor._load` omits the optional `path` parameter its siblings carry.
- `SKILL.md`: "built for **reading that book without a dictionary.**" reads
  awkwardly — a leftover from an edit that removed a longer phrase around it.
- `reference/pipeline.md`: "It then sorts by first appearance" is true of every
  default install but not of `[select] order = "frequency"`.
- `reference/pipeline.md`: the `--unstrike` clause trails a sentence covering both
  approved and struck words, though only struck words can be unstruck.
- `tests/test_check_expect.py`: three tests unpack return values they never assert
  on. Each asserts its own named behaviour, so nothing is unpinned.

---

## Planned

Four directions, in the order that gets the most out of the least work. Each says
what it breaks, because two of them change the Anki note type — and by this
repository's own [versioning policy](README.md#choosing-the-number) that is a
major, since Anki matches note fields by ordinal on re-import.

### 1. A place to look at words and choose them

The largest human cost in the pipeline is vetting: a 1,400-word pool is about
fourteen sittings, and today each one is a text file marked `+` and `-` by hand.
Nothing about that is wrong, and everything about it is joyless. The pool already
holds everything a decision needs — level, frequency, first chapter, the flags and
their reasons, whether a usable quote exists.

A page showing that, with the marks written back as the same `state.log` rows
`select --accept` produces, would change the least pleasant part of the plugin
without touching its model of state. It could show what is already known and
currently has nowhere to be seen: which cards are blocked and by what claim, what
the plan has left, which words were struck and why.

**Breaks nothing.** No note-type change, no config change, no new dependency if it
stays a generated page plus `http.server` from the standard library, which is what
`preview.py` already demonstrates is enough.

**Do this first** — it is independent of everything below and pays back per book
rather than once.

### 2. Configurable cards

Two different things wear this name, and they are worth separating.

**Rendering** — which blocks appear, in what order, whether DETAILS folds. Cheap
and safe: every field already exists, and the template decides what is shown.
`--flat` and `--no-cloze` are the beginning of this.

**Authoring** — which blocks the writer is asked to produce at all. This saves the
expensive part, since the tail blocks are most of the writing budget, and someone
who never opens false friends should not pay for them. It changes what is in a
card, so it changes `card_hash` and invalidates existing verdicts — an annoyance,
not a hazard, and the design already treats a changed card as unverified rather
than wrongly verified.

**Breaks nothing structurally**, provided configuration never removes a *field*.
Fields are the note type; blocks are the template.

### 3. Any translation language

The pair is welded in at the field names (`Translation_RU`), the CSS class, the
Latin-or-Cyrillic script check, both card templates, the preview, and the
Russian-specific reasoning in `writing-standards.md` — the false-friends rule
needs to know the target language's borrowing history.

Most of the design for this already exists: it was worked out and then set aside
deliberately, and the notes are worth re-reading before starting. In particular
the script check should become a within-slice consistency test rather than a
language-to-script table, so that it works identically for Spanish and Russian and
needs no list that is only ever as long as its sample.

**Breaks the note type** — `Translation_RU` becomes `Translation_L1`. Anki matches
by ordinal, so existing notes survive and keep their review history, but this is a
major and should ship with everything else that wants one.

### 4. Any source language

The expensive one, and the reason it is last.

English is not a setting here; it is five separate things. The CEFR wordlists
(CEFR-J and Octanove) are English. `en_core_web_sm` is English. `cmudict` gives
English transcription. Phrasal verbs are an English category extracted from an
English dependency parse. And `fill_quotes.forms()` is hand-written English
morphology.

For another language you need a CEFR-equivalent wordlist, which for most languages
does not exist — the fallback is the frequency banding the plugin already uses for
unlisted words, and whether that is good enough is the question to answer *before*
writing anything. A spaCy model usually exists; a transcription source varies; the
lemmatiser can replace `forms()`; and the phrasal-verb concept simply does not
transfer.

This is why it is a **sibling plugin sharing `book_source.py`**, not a flag.
Chapter detection is the one part that is genuinely language-agnostic — it never
matches the word "chapter" and never needs a number in a heading — and it is
already the piece with a regression baseline behind it.

**Gated on (3).** Doing the source language first would mean building the
target-language abstraction twice.

---

## Sequence

```
1. Word browser        independent, biggest return per book
2. Card rendering      cheap, safe, no version consequence
   Card authoring      saves generation cost, invalidates verdicts
3. Any translation     one major, with the note-type change
4. Any source          a sibling plugin, after 3
```

Everything in **Known limitations** above is small enough to ride along with
whichever of these opens the file it lives in, except the two that deserve their
own moment: making `tests/_util.py` find the plugin by searching upward, which
frees the suite to stop shipping, and deciding whether the detection baseline
should be rebuilt from public-domain books so it can be committed.
