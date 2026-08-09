---
description: Check that every stage's dependencies are present before starting work
argument-hint: "[book directory]"
---

Use the `book2anki` skill.

```
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/doctor.py --book ${1:-.}
```

Run this before the first command on a new machine, and again whenever a step
fails with an import error. It checks every stage, not just the first — a build
that dies on a missing `genanki` after forty cards are written is the failure
this exists to prevent.

Report what is missing and which command it breaks. If nothing is missing, say so
in one line and move on; do not narrate a clean report.

Two notes worth acting on even though they are not blocking:

- **no virtualenv active** — the packages are probably in one, and Claude Code
  inherits the shell it was started from. Restart it from the activated shell, or
  set `[tool] python` in `book.toml` and use `bin/b2a`.
- **book.toml newer than profile.json** — if `levels`, `min_occurrences` or the
  `[source]` settings changed, the profile is stale and `analyse` needs rerunning.
  Say plainly that rerunning will not restore words already struck in `state.log`.
