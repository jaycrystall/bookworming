---
description: Lint the cards, pull quotes and statistics from the EPUB, compile the .apkg
argument-hint: "[--no-quotes] [--strict] [--flat]"
---

Use the `book2anki` skill.

Read `${CLAUDE_PLUGIN_ROOT}/skills/book2anki/steps/5-build.md` and follow it.
That file is the single description of this step; everything it needs — the
command line, the flags, what to report — lives there, so this one stays thin
and the two cannot drift apart.

Arguments: `$ARGUMENTS`

Scripts are at `${CLAUDE_PLUGIN_ROOT}/scripts/`. Run them from the book
directory, the one holding `book.toml`.
