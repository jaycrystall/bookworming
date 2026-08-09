#!/usr/bin/env python3
"""
verify.py — an independent reader checks the written cards before they ship.

    python3 verify.py --config book.toml --emit          work for the next agent
    python3 verify.py --config book.toml --accept F      read its verdicts back
    python3 verify.py --config book.toml --status
    python3 verify.py --config book.toml --override fret --reason "..."

The writer of a card is the worst judge of it, so the checker never sees the
writing prompt: it gets the headword and the finished card and nothing else — no
profile, no book quote, no writing standards. A checker holding the style guide
reports style, and style disagreements are cheap and numerous enough to bury the
few factual ones that justify the pass.

A verdict is keyed by a hash of the fields the *writer* produced. Quotes,
statistics and cloze fields are computed at build, so rebuilding never
invalidates a verdict; editing a definition always does. An override is stored
under the same hash, which gives it the property an override should have — it
expires the moment the card it excused is changed.

`--emit` writes the cold text the checker sees, `verify/pending.cards`, and a
companion the checker never sees, `verify/pending.keys.json`, mapping each
emitted word to the `card_hash` it had at that moment. `--accept` trusts
neither the verdicts file nor the current card text alone: it only stores a
verdict when the word's *current* hash still matches what was emitted. If the
card was edited in between, or the companion file is missing or does not
mention the word, the verdict is skipped and reported rather than guessed onto
whatever text happens to be there now — that guess is exactly how an `ok`
lands on unchecked text, or a `factual` finding outlives the defect it named.

Stdlib only.
"""
# Drop this dir from sys.path so it can't shadow stdlib. See build_deck.py.
import os as _os, sys as _sys
_HERE = _os.path.realpath(_os.path.dirname(__file__))
_sys.path[:] = [p for p in _sys.path
                if _os.path.realpath(p or _os.getcwd()) != _HERE]
del _os, _sys, _HERE

import argparse, hashlib, importlib.util, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))


def _load(name):
    sp = importlib.util.spec_from_file_location(name, os.path.join(HERE, name + ".py"))
    m = importlib.util.module_from_spec(sp); sys.modules.setdefault(name, m)
    try: sp.loader.exec_module(m)
    except SystemExit: pass
    return m


# Everything build computes rather than the writer. These fields are filled
# in (or overwritten) at build time — some rejected from writer input
# upstream, others simply recomputed by build_apkg.py regardless of what a
# writer set — so none of them can be part of a card's identity. Cloze_On is
# NOT here: build_deck.enrich only fills it in when the writer left it blank
# (`if not c.get("Cloze_On")`), so a writer-set value survives untouched and
# is genuine writer content, not something build computes regardless of input.
COMPUTED = ("Book_Sentence", "Book_Sentence_2", "Stat_First", "Stat_Freq",
            "Register_Verdict", "Cloze_Front", "Cloze_Source")

SEVERITIES = ("factual", "questionable", "stylistic")
BLOCKS = ("factual",)


def card_hash(card):
    """Identity of a card as its writer left it.

    Fields whose stripped value is empty are skipped entirely, so a card
    carrying e.g. Collocations="" hashes the same as one where Collocations
    is absent altogether — both mean the same thing and render identically,
    and an edit that merely drops an empty field must not look like a change.

    Deliberately covers more fields than SHOWN below: Book_Ref and Tags are
    never shown to the checker, but editing either still changes this hash and
    invalidates a verdict. That is the safe direction — a verdict can go stale
    on a field the checker never saw, but it can never be re-used on writer
    content that changed unnoticed. Do not "fix" this by widening COMPUTED to
    match SHOWN; that would move identity the unsafe way.
    """
    parts = []
    for field in sorted(k for k in card
                        if not k.startswith("_") and k not in COMPUTED):
        val = card[field]
        if isinstance(val, (list, tuple)):
            val = "\n".join(val)
        val = (val or "").strip()
        if not val:
            continue
        parts.append(f"{field}\x00{val}")
    return hashlib.sha256("\x01".join(parts).encode("utf-8")).hexdigest()[:16]


def store_path(book_dir, slice_name):
    """Beside the slice's quotes, so one slice's artefacts stay together."""
    return os.path.join(book_dir, "gen", slice_name + ".verdicts.json")


def load_store(path):
    """A missing store means "nothing checked yet" and is ordinary.

    A store that exists but will not parse is not ordinary, and must never be
    read as an empty one: `blocking()` would then find no findings, and a card
    a checker called false would ship as though it had passed. Damage has to
    stop the build, so it is raised — with the file named, because the reader
    has to go and look at it.
    """
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (FileNotFoundError, NotADirectoryError):
        return {}
    except json.JSONDecodeError as e:
        raise ValueError(f"{path} is not readable JSON ({e}). A damaged verdict "
                         f"store cannot be told from an empty one, so the build "
                         f"stops here: repair the file, or delete it and run "
                         f"verify again for the slice it covers.") from None


def save_store(path, store):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(store, fh, ensure_ascii=False, indent=1, sort_keys=True)
        fh.write("\n")


def keys_path(book_dir):
    """Beside pending.cards, but never shown to the checker.

    Maps each emitted word to the card_hash it had at emit time, so --accept
    can tell a verdict about unchanged text from a verdict about text nobody
    checked.
    """
    return os.path.join(book_dir, "verify", "pending.keys.json")


def emit_keys(cards):
    """The mapping --emit writes and --accept reads back.

    It lives in one function so the two halves cannot drift apart. A test that
    built this mapping by hand would keep passing if --emit changed how it keys
    a word — and the binding would then be broken in production while the suite
    stayed green, which is exactly the failure the binding exists to prevent.

    Words are keyed lowercased and stripped because that is what
    `parse_verdicts` produces from a `= word` header.
    """
    return {c["Word"].strip().lower(): card_hash(c) for c in cards}


def load_keys(path):
    """None means "no emit record at all" — distinct from an empty {}, which
    would silently treat every word as absent one at a time instead of saying
    so once.

    A file that exists but will not parse is neither: treating damage as "no
    record" would skip every verdict for a reason that misdescribes what
    happened, so it is raised instead.
    """
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (FileNotFoundError, NotADirectoryError):
        return None
    except json.JSONDecodeError as e:
        raise ValueError(f"{path} exists but is not readable JSON ({e}). "
                         f"Delete it and run --emit again.") from None


def save_keys(path, keys):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(keys, fh, ensure_ascii=False, indent=1, sort_keys=True)
        fh.write("\n")


def apply_verdicts(verdicts, by_word, book_dir):
    """Store each verdict under the hash the word had when it was emitted.

    A verdict is stored only when the card's current card_hash still equals
    what pending.keys.json recorded at emit time. Anything else — the card
    edited since, the companion file missing, or the word simply absent from
    it (a hand-written verdicts file, say) — is skipped rather than guessed
    onto whatever text happens to be there now.

    Returns (touched, blocked, skipped): the store files written (already
    saved), how many stored verdicts carry a blocking finding, and
    [(word, reason)] for everything that was not stored.
    """
    keys = load_keys(keys_path(book_dir))
    touched, skipped, blocked = {}, [], 0
    for word, findings in verdicts.items():
        c = by_word[word]
        current = card_hash(c)
        if keys is None or word not in keys:
            skipped.append((word, "no emit record for this word — re-emit and "
                                   "check it again"))
            continue
        if keys[word] != current:
            skipped.append((word, "the card changed after being sent for "
                                   "checking — re-emit and check it again"))
            continue
        p = store_path(book_dir, slice_of(c))
        store = touched.setdefault(p, load_store(p))
        store[current] = {"word": c["Word"], "findings": findings, "override": None}
        if any(f["severity"] in BLOCKS for f in findings):
            blocked += 1
    for p, store in touched.items():
        save_store(p, store)
    return touched, blocked, skipped


def blocking(store, card):
    """Unresolved factual findings against this exact version of this card.

    A card nobody has checked does not block — that is what --status is for.
    An edited card has a new hash, so a previous override cannot follow it.
    """
    rec = store.get(card_hash(card))
    if not rec or rec.get("override"):
        return []
    return [f for f in rec.get("findings", []) if f.get("severity") in BLOCKS]


# ------------------------------------------------------------------ cold view
# What the checker is allowed to see. Not a formatting choice: everything absent
# here is absent on purpose.
SHOWN = ("Word", "POS_IPA", "Level", "Definition_EN", "Translation_RU",
         "Examples", "Collocations", "Word_Family", "Synonyms", "Antonyms",
         "False_Friends", "Register")


def render_card(card):
    L = [f"= {card['Word'].strip()}"]
    for f in SHOWN[1:]:
        val = card.get(f)
        if isinstance(val, (list, tuple)):
            val = "\n".join(val)
        val = (val or "").strip()
        if not val:
            continue
        head, *rest = val.split("\n")
        L.append(f"{f:<15}{head}")
        L += [" " * 15 + r for r in rest]
    return "\n".join(L)


def slice_of(card):
    """The slice a card came from — 'ch03/slice-01' from 'ch03/slice-01.py'."""
    src = card.get("_src") or ""
    return re.sub(r"\.py$", "", src)


def pending(cards, book_dir):
    out = []
    for c in cards:
        store = load_store(store_path(book_dir, slice_of(c)))
        if card_hash(c) not in store:
            out.append(c)
    return out


def parse_verdicts(text):
    """The checker's reply: '= word', then 'ok' or '<severity>  <claim>' lines."""
    out, cur = {}, None
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.rstrip()
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line.startswith("= "):
            cur = line[2:].strip().lower()
            out.setdefault(cur, [])
            continue
        if cur is None:
            raise ValueError(f"line {n}: a finding before any '= word'")
        if line.strip().lower() == "ok":
            continue
        sev, _, claim = line.strip().partition(" ")
        sev, claim = sev.lower(), claim.strip()
        if sev not in SEVERITIES:
            raise ValueError(f"line {n}: unknown severity {sev!r}, "
                             f"expected one of {', '.join(SEVERITIES)}")
        if not claim:
            raise ValueError(f"line {n}: {sev} with no claim. Say what is false "
                             f"and why, or drop the line")
        out[cur].append({"severity": sev, "claim": claim})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="book.toml")
    ap.add_argument("--emit", nargs="?", const=40, type=int, metavar="N",
                    help="write up to N unverified cards for a checker")
    ap.add_argument("--accept", metavar="FILE", help="read a checker's verdicts back")
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--override", metavar="WORD")
    ap.add_argument("--reason", default="")
    a = ap.parse_args()

    an = _load("analyse")
    ci = _load("cards_io")
    cfg = an.load_config(a.config)
    root = cfg["_dir"]
    cards = ci.load_cards(os.path.join(root, "cards"))
    by_word = {c["Word"].strip().lower(): c for c in cards}

    if a.emit is not None:
        if a.emit <= 0:
            sys.exit(f"--emit needs a positive count, got {a.emit} "
                     f"(default is 40; omit the value to use it)")
        todo = pending(cards, root)[:a.emit]
        if not todo:
            print("nothing to verify — every card has a verdict for its current text",
                  file=sys.stderr)
            return 0
        out = os.path.join(root, "verify", "pending.cards")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "w", encoding="utf-8") as fh:
            fh.write("# Each block is one finished card, shown cold. Reply with\n"
                     "#   = <word>\n#   ok\n# or one line per finding:\n"
                     "#   factual|questionable|stylistic  <what is wrong, and why>\n\n")
            fh.write("\n\n".join(render_card(c) for c in todo) + "\n")
        # Not shown to the checker — pending.cards stays exactly as cold as it
        # was. This is how --accept tells "still the text I checked" from
        # "edited since", instead of guessing from whatever text is current.
        save_keys(keys_path(root), emit_keys(todo))
        print(f"{len(todo)} card(s) -> {out}", file=sys.stderr)
        return 0

    if a.accept:
        with open(a.accept, encoding="utf-8") as fh:
            verdicts = parse_verdicts(fh.read())
        unknown = [w for w in verdicts if w not in by_word]
        if unknown:
            sys.exit(f"not cards in this book: {', '.join(sorted(unknown)[:5])}")
        touched, blocked, skipped = apply_verdicts(verdicts, by_word, root)
        recorded = len(verdicts) - len(skipped)
        print(f"{recorded} verdict(s) recorded in {len(touched)} file(s); "
              f"{blocked} card(s) now block the build", file=sys.stderr)
        if skipped:
            print(f"{len(skipped)} verdict(s) skipped (not stored) — these "
                  f"cards changed after being sent for checking, or were never "
                  f"emitted, and need re-emitting before their verdicts can be "
                  f"accepted:", file=sys.stderr)
            for w, reason in sorted(skipped):
                print(f"  {w}: {reason}", file=sys.stderr)
            return 1
        return 0

    if a.override:
        w = a.override.strip().lower()
        if w not in by_word:
            sys.exit(f"no card for {a.override!r}")
        if not a.reason.strip():
            sys.exit("--override needs --reason: why the finding is wrong")
        c = by_word[w]
        p = store_path(root, slice_of(c))
        store = load_store(p)
        rec = store.get(card_hash(c))
        if not rec:
            sys.exit(f"{w} has no verdict for its current text — verify it first")
        rec["override"] = {"reason": a.reason.strip()}
        save_store(p, store)
        print(f"{w}: findings overridden. This lapses if the card is edited.",
              file=sys.stderr)
        return 0

    # --status, and the default
    unver = pending(cards, root)
    blocked = [c for c in cards
               if blocking(load_store(store_path(root, slice_of(c))), c)]
    print(f"{len(cards)} card(s): {len(cards) - len(unver)} verified, "
          f"{len(unver)} not yet, {len(blocked)} blocking the build")
    for c in blocked[:20]:
        for f in blocking(load_store(store_path(root, slice_of(c))), c):
            print(f"  {c['Word']}: {f['claim']}")
    return 0


if __name__ == "__main__":
    # A damaged pending.keys.json or verdict store raises rather than being
    # guessed at; every subcommand can hit one, so it is caught here once.
    try:
        sys.exit(main())
    except ValueError as e:
        sys.exit(str(e))
