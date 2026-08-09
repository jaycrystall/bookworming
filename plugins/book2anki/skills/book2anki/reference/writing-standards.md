# Writing standards

Read this before writing cards. The schema says which fields exist; this says
what makes a field worth the seconds it costs to review. The deck will run to
thousands of cards, and every block is read many times — a block that adds
nothing is a tax on all of them.

## Length budgets

Measured on finished cards, the blocks came out at these sizes and the largest
were the least disciplined, not the most useful. Treat these as ceilings, not
targets — under is fine, over needs a reason.

| block | ceiling |
|---|---|
| `def` | 30 words, or 25 per numbered sense |
| `ru` | 3 variants |
| `ref` | 20 words, one line, and empty when the usage is ordinary |
| `ex` | 3 sentences, 15 words each |
| `col` | 4 items |
| `fam` | 4 forms, gloss only the unpredictable ones, 8 words per gloss |
| `syn` | 5 items, 6 words per parenthetical |
| `ant` | 4 items |
| `ff` | 25 words |
| `reg` | verdict plus 20 words |

The reason to have ceilings at all: a card is read many times and written once,
so every extra clause is paid for on every review. `reg` was the most expensive
block on the finished deck purely because nothing capped it.

## The test for every block

Would the reader, meeting this word cold on page 200, be helped by this line?
If a block would only restate the definition in other words, leave it out. Empty
blocks disappear from the card; padded ones stay forever.

## The format you write in

Cards are written as a compact text slice, not as python — see
`cards_from_text.py` for the grammar. Each block is one tag: `def`, `ru`, `ref`,
`ex` (three times), `col`, `fam`, `syn`, `ant`, `ff`, `reg`. A line indented by
whitespace continues the tag above it.

You do not write the headword's level, part of speech, IPA or tags. They are
joined in from `profile.json`, so there is nothing to keep in step and no way to
contradict it. IPA in particular is a dictionary lookup and not yours to guess.

## Definition_EN

Learner-dictionary register: plain, concrete, no circularity. Aim at the sense
the book uses, and add other senses only when the reader will meet them. Thirty
words is the ceiling; most words need fewer.

Where a word has genuinely distinct senses, number them `(1) … (2) …` — the
renderer turns that into a numbered list. Do this only when the senses really
diverge, not to split hairs.

Put the discriminating detail in, not just the gloss. "Completely" is a poor
definition of *utterly*; "completely — it attaches almost exclusively to
negative or extreme words, so *utterly ruined* is natural where *utterly
pleased* is not" is a usable one.

## Translation_RU

Two or three variants, comma-separated, the book's sense first. Never more than
three — a longer list is a sign the sense has not been pinned down. Do not translate
the definition; the Russian is a hook back to a concept the reader already has,
not a substitute for reading the English.

## Examples

Three sentences, written by you. They are the only place the reader sees the
word working outside the book, so they carry real weight. Requirements:

- **Not from the book, and not set in the book.** No Martians, no Jubal. The
  examples exist to show the word working in the world the reader lives in.
- **Cover different constructions**, not three variations on one frame. If the
  word takes a `that`-clause, a preposition and an object, show all three.
- **Ordinary registers.** Work, conversation, news. Concrete beats abstract.
## Words flagged `rare-sense`

The batch file marks a word whose headword is everyday English but whose sense
in this book is advanced — `cast`, `drive`, `wing`, `strike`. Its level was
capped at B2 for that reason.

These need a different hand. The definition must lead with the sense the book
uses and say plainly that the common sense is not what is being learned. The
synonyms must belong to that sense only, or the card quietly teaches an
equivalence that does not hold. And the examples should show the book's sense
at least twice, since one example among three reads as the exception.

## Collocations

The frames the word actually appears in, ` · `-separated. Mark the ones that are
fixed or restricted: `don't let it fret you (dated, transitive)`. A collocation
list without those notes is just a longer definition.

## Word_Family

Four forms at most, and the value is in the annotations rather than the count:

- gloss a derived form whose meaning is not predictable — `notional (adj —
  theoretical, on paper only)`, not just `notional`
- flag homographs that are unrelated in sense — *utter* (v) "to speak" beside
  *utterly*; a guitar *fret* beside the verb
- say so when the family is a dead end — `scoundrelly (rare, jocular);
  essentially a dead end` saves the reader hunting for forms that do not exist
- point out the free wins: *stir up* gives *a stir*, *stirring*, *stirrings*

## Synonyms

Never a bare list. At C1 the entire learning is in the differences, so each
synonym carries a short parenthetical — register, strength, or typical object —
in six words or fewer. Five synonyms is plenty; the sixth is decoration.

> rogue (lighter, often affectionate) · rascal (mildest, used of children) ·
> villain (darker, genuinely bad) · knave (archaic) · cad (dated, of a man
> toward women)

Where the word has numbered senses, split the synonyms the same way, or the card
quietly teaches a false equivalence.

## Antonyms

Same discipline. Say plainly when there is no true opposite rather than
inventing one — `no true opposite — contrast with: fact · certainty · hard
evidence` is honest and still useful.

## False_Friends

Fires on maybe 8% of words. Three things belong here:

- a Russian word that looks like it but is not — and be right about it; a
  strained pairing is worse than an empty block
- English words genuinely confused with it — *assure / ensure / insure*
- homographs that are separate words

Move such notes here rather than duplicating them in the definition or the word
family.

## Register

**The first words must be one of exactly four verdicts**, followed by ` — ` and
the explanation. The renderer parses them into a coloured chip beside the level:

| verdict | when |
|---|---|
| `Safe to use` | the reader can put this in their own writing |
| `Use with care` | safe but constrained — a narrow collocation range, a strong judgement it carries |
| `Recognition only` | reading it is fine, producing it will sound wrong |
| `Mixed` | one sense or construction is safe, another is not |

Anything else and the chip silently fails to build. The linter catches it.

Say something the reader can act on, in twenty words after the verdict.
`Recognition only — deliberately old-fashioned, lands as playful today` earns
its space. "Formal" does not, and neither does a third sentence qualifying the
second.

This block exists because a book teaches its own era's register. Without it the
deck quietly trains the reader to write like the narrator.

## Book_Ref

**One line, twenty words at most.** It is the caption under a single quote, not
an essay. Nothing reads it but the reader, and nothing parses it — the chapter is
known from the profile, so do not name chapters to steer anything.

Spend the line only when the book's usage is unusual: a word carrying more
weight than in ordinary English, an archaic construction, a sense that will
mislead. When the usage is ordinary, leave the field empty; the quote speaks for
itself and the chapter is printed under STATISTICS anyway.

## Level

Take it from the approved batch file, which carries the wordlist level where one
exists. When the batch says the level was estimated from frequency rather than
looked up, use your own judgement and prefer the more conservative level — an
easy word tagged C1 wastes a slot; a hard word tagged B1 gets suspended and
forgotten.
