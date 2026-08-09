---
description: Turn approved words into chapter-grouped slices with quotes, and generate the plan
argument-hint: ""
---

Use the `book2anki` skill.

Read `${CLAUDE_PLUGIN_ROOT}/skills/book2anki/steps/3-process.md` and follow it.
That file is the single description of this step; everything it needs — the
command line, the flags, what to report — lives there, so this one stays thin
and the two cannot drift apart.

Arguments: `$ARGUMENTS`

Scripts are at `${CLAUDE_PLUGIN_ROOT}/scripts/`. Run them from the book
directory, the one holding `book.toml`.
