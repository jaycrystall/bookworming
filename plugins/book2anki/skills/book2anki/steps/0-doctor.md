# Step 0 — doctor

```bash
python3 <plugin>/scripts/doctor.py --book .
```

Before the first command on a new machine, and after any import error.

Every stage's dependencies are listed, not just the first one. The failure this
prevents happened for real: a build died on `ModuleNotFoundError: genanki` in the
middle of the work, after forty cards had been written, because the check that
existed then covered only what `analyse` needed.

Once a `cards/` directory exists, doctor also reports verification: how many
cards have no verdict yet (a note, not a blocker — nothing has run the check),
and how many carry an unresolved `factual` finding for their current text
(a blocker — `build` refuses to compile while one stands). Verified clean,
verification prints `ok`; an unresolved finding is the one row here that turns
the whole report red on its own, because it is the one the build itself will
also refuse on.

## Installing what is missing

```bash
pip install -r <plugin>/requirements.txt
python -m spacy download en_core_web_sm
```

Versions are pinned to a minor release. A floating spacy has already caused
trouble on new Python releases, where the wheels for a version lag the release
and pip falls back to building from source.

## The two notes that matter

**No virtualenv active.** The packages are usually in one, and Claude Code
inherits whatever shell started it. Either restart it from the activated shell,
or set `[tool] python` in `book.toml` and call scripts through `bin/b2a`, which
resolves the interpreter from `$BOOK2ANKI_PYTHON`, then `[tool] python`, then
`$VIRTUAL_ENV`. Without that, a forgotten activation reads as a missing
dependency, which is how it read repeatedly on the first run.

**book.toml newer than profile.json.** If `levels`, `min_occurrences` or the
`[source]` settings changed, the profile is stale. Rerunning `analyse` fixes it —
but say plainly that it will not restore words already struck in `state.log`,
because those are a separate record and rerunning does not touch them.
