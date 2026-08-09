#!/usr/bin/env python3
"""
cards_io.py — read the generated card modules.

Separate from build_deck because build_deck imports the deck writer, and the
deck writer imports genanki. verify runs before any deck is written and must
not need it; nor must the test suite.

Stdlib only.
"""
import glob, importlib.util, os, re, sys

LIST_FIELDS = ("Examples",)


def load_cards(cards_dir):
    """Every module under cards/, at any depth — v2 files them by chapter."""
    out, seen = [], {}
    for path in sorted(glob.glob(os.path.join(cards_dir, "**", "*.py"), recursive=True)):
        if os.path.basename(path).startswith("_"): continue
        key = re.sub(r"\W+", "_", os.path.relpath(path, cards_dir))[:-3]
        sp = importlib.util.spec_from_file_location("cards_" + key, path)
        mod = importlib.util.module_from_spec(sp)
        sys.modules.setdefault("cards_" + key, mod)
        try: sp.loader.exec_module(mod)
        except SystemExit:
            print(f"  {os.path.relpath(path, cards_dir)}: module called exit; harvesting cards anyway",
                  file=sys.stderr)
        for c in getattr(mod, "CARDS", []):
            c = dict(c); c["_src"] = os.path.relpath(path, cards_dir)
            w = c["Word"].strip().lower()
            if w in seen:
                print(f"  duplicate word {c['Word']!r}: {seen[w]} and {c['_src']}",
                      file=sys.stderr)
                continue
            seen[w] = c["_src"]
            for f in LIST_FIELDS:
                if isinstance(c.get(f), (list, tuple)): c[f] = "\n".join(c[f])
            out.append(c)
    return out
