---
description: Write the card content for one slice
argument-hint: "<slice words file>"
---

Use the `book2anki` skill.

Read `${CLAUDE_PLUGIN_ROOT}/skills/book2anki/steps/generate-slice.md` and follow it.
That file is the single description of this step; everything it needs — the
command line, the flags, what to report — lives there, so this one stays thin
and the two cannot drift apart.

Arguments: `$ARGUMENTS`

Scripts are at `${CLAUDE_PLUGIN_ROOT}/scripts/`. Run them from the book
directory, the one holding `book.toml`.
