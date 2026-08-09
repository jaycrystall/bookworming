# Write one slice of cards

This is your whole task. You have no history and need none: the cards written
before yours are of no use to you, which is exactly why you are in a fresh
context.

## What you were given

| | |
|---|---|
| `<slice>.words` | 30–35 words with their level, part of speech, frequency, chapter and flags |
| `<slice>.quotes.json` | a quote for each word, already chosen from the chapter where it first appears |
| `reference/card-spec.md` | the fields and which of them are computed |
| `reference/writing-standards.md` | how each block is written, and its length ceiling |

You do not have the book, the profile, or any other slice. You do not need them.
Do not go looking: the quotes are already picked and reading the EPUB again would
only produce a different sentence for no gain.

## What you write

One compact text block per word, in the order the words appear in the `.words`
file. The grammar is in `cards_from_text.py`; the short version:

```
= fret
def To worry continuously about small things, turning the worry over in your
    mind instead of acting on it.
ru  беспокоиться по мелочам, изводить себя, дёргаться
ref Ch. 12 — the dated transitive 'don't let it fret you' appears later.
ex  Stop fretting about the code review — it will land tomorrow.
ex  She fretted over every comma in the contract for a week.
ex  Don't let the raw numbers fret you; the trend is what matters.
col fret about / over sth · quit fretting · don't let it fret you (dated)
fam fretful (adj — restless and complaining, most often of a baby) · fretfully
syn worry · fuss · stew (informal) · agonize (stronger) · brood (darker)
ant relax · rest easy · take it in one's stride · shrug sth off
ff  A fret is also the metal ridge on a guitar neck.
reg Mixed — the intransitive verb is safe, the transitive is recognition only.
```

`ref`, `ff` and `fam` may be left out. Everything else is required. A line
indented by whitespace continues the tag above it.

**Never write the level, part of speech, transcription or tags.** They are joined
in from the profile. The level especially: restating it is how words silently
lost the gap card they had earned, and there is no case where your judgement of
the level should replace the profile's.

## Two things to watch in the words file

`rare-sense` means the headword is everyday English and only the sense used in
this book is advanced — `cast`, `drive`, `strike`. Lead the definition with that
sense, keep the synonyms inside it, and let two of the three examples show it.

`quote:none` means no usable sentence was found in the word's own chapter. Write
the card as normal; the book block will simply not appear.

## Finishing

```
python3 <plugin>/scripts/cards_from_text.py <slice>.txt \
        --profile profile.json -o <out_file>
```

It writes nothing if a register verdict is missing, an example is short of three,
a headword is not in the pool, a tag is unknown, or a field contains a script
that is neither Latin nor Cyrillic. Fix the text file and run it again. Never
edit the generated module — it is regenerated and your edit would vanish.

Then report exactly one line and stop:

```
<slice>: N cards, M with rare-sense, K without a quote
```

Do not summarise the words, quote your own output, or comment on the vocabulary.
The parent only needs to know the slice landed.
