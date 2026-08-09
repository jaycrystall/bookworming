#!/usr/bin/env python3
"""
doctor.py — check that everything a stage needs is present, before the stage runs.

    python3 doctor.py                 the toolchain
    python3 doctor.py --book .        the toolchain plus this book directory

This exists because of one failure on the first real run: the build died with
`ModuleNotFoundError: genanki` in the middle of the work, after forty cards had
already been written. The dependency check that existed at the time covered only
what `analyse` needed, so the gap was invisible until the last step.

Two things follow from that. Every stage's requirements are listed here, not just
the first one. And the report says which command each missing piece breaks, so a
gap can be judged rather than merely noticed.

Stdlib only, and deliberately tolerant: a missing dependency for a stage you are
not running is a note, not a failure.
"""
# Drop this dir from sys.path so it can't shadow stdlib. See build_deck.py.
import os as _os, sys as _sys
_HERE = _os.path.realpath(_os.path.dirname(__file__))
_sys.path[:] = [p for p in _sys.path
                if _os.path.realpath(p or _os.getcwd()) != _HERE]
del _os, _sys, _HERE

import argparse, importlib.util, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def _load(name):
    sp = importlib.util.spec_from_file_location(name, os.path.join(HERE, name + ".py"))
    m = importlib.util.module_from_spec(sp); sys.modules.setdefault(name, m)
    try: sp.loader.exec_module(m)
    except SystemExit: pass
    return m

# module -> (pip name, which commands stop working without it)
DEPS = {
    "spacy":    ("spacy", "analyse"),
    "wordfreq": ("wordfreq", "analyse"),
    "cmudict":  ("cmudict", "analyse (transcription; cards get the part of speech alone)"),
    "genanki":  ("genanki", "build"),
}
OK, WARN, BAD = "ok", "warn", "MISSING"


class Report:
    def __init__(self):
        self.rows, self.fatal, self.warned, self.dep_fatal = [], 0, 0, 0

    def add(self, status, what, detail="", dep=False):
        """dep=True marks a BAD row that `pip install -r requirements.txt` (plus
        the spaCy model download) actually fixes, so main() can tell that remedy
        apart from a blocking row of another kind — a factual finding blocking
        the build is not a missing package, and telling someone to pip install
        for it is actively misleading."""
        self.rows.append((status, what, detail))
        if status == BAD:
            self.fatal += 1
            if dep:
                self.dep_fatal += 1
        elif status == WARN:
            self.warned += 1

    def print(self):
        w = max(len(r[1]) for r in self.rows) + 2
        for status, what, detail in self.rows:
            mark = {OK: "  ", WARN: " !", BAD: " x"}[status]
            print(f"{mark} {what:<{w}}{status:<9}{detail}")


def check_python(rep):
    v = sys.version_info
    ver = f"{v.major}.{v.minor}.{v.micro}"
    if v < (3, 11):
        rep.add(BAD, "python", f"{ver} — 3.11+ required, tomllib is stdlib from 3.11")
    else:
        rep.add(OK, "python", f"{ver} at {sys.executable}")


def check_interpreter(rep):
    """
    The commands say `python3`. If that is not the interpreter holding the
    packages, every step fails with an import error that looks like a missing
    dependency rather than the wrong python — which is exactly how it read on the
    first run.
    """
    venv = os.environ.get("VIRTUAL_ENV")
    real = os.path.realpath(sys.executable)
    if venv and real.startswith(os.path.realpath(venv)):
        rep.add(OK, "interpreter", f"virtualenv active: {venv}")
    elif venv:
        rep.add(WARN, "interpreter",
                f"VIRTUAL_ENV is {venv} but running {real} — activate it, or the "
                f"packages will not be found")
    else:
        rep.add(WARN, "interpreter",
                "no virtualenv active; make sure this is the python holding the "
                "packages, and start Claude Code from the same shell")


def check_deps(rep):
    for mod, (pip_name, breaks) in DEPS.items():
        if importlib.util.find_spec(mod) is None:
            rep.add(BAD if mod != "cmudict" else WARN, mod,
                    f"pip install {pip_name} — without it: {breaks}", dep=True)
            continue
        ver = ""
        try:
            import importlib.metadata as md
            ver = md.version(pip_name)
        except Exception:
            pass
        rep.add(OK, mod, ver)


def check_spacy_model(rep):
    if importlib.util.find_spec("spacy") is None:
        rep.add(BAD, "en_core_web_sm", "install spacy first", dep=True)
        return
    if importlib.util.find_spec("en_core_web_sm") is None:
        rep.add(BAD, "en_core_web_sm",
                "python -m spacy download en_core_web_sm — without it: analyse",
                dep=True)
        return
    try:
        import spacy
        rep.add(OK, "en_core_web_sm", spacy.load("en_core_web_sm").meta["version"])
    except Exception as e:
        rep.add(BAD, "en_core_web_sm", f"present but will not load: {e}")


def check_data(rep):
    d = os.path.join(HERE, "data")
    csvs = sorted(f for f in os.listdir(d)) if os.path.isdir(d) else []
    if len([f for f in csvs if f.endswith(".csv")]) >= 2:
        rep.add(OK, "CEFR wordlists", ", ".join(f[:28] for f in csvs if f.endswith(".csv")))
    else:
        rep.add(BAD, "CEFR wordlists", f"expected two csv files in {d}")


def check_transcription(rep):
    if importlib.util.find_spec("cmudict") is None:
        return
    try:
        sp = importlib.util.spec_from_file_location("ipa", os.path.join(HERE, "ipa.py"))
        m = importlib.util.module_from_spec(sp)
        sys.modules.setdefault("ipa", m)
        sp.loader.exec_module(m)
        got = m.transcribe("cherish")
        rep.add(OK if got else WARN, "transcription", got or "dictionary loaded but empty")
    except Exception as e:
        rep.add(WARN, "transcription", f"{type(e).__name__}: {e}")


def check_defaults_documented(rep):
    """
    Every option in analyse.py's DEFAULTS must also appear in templates/book.toml,
    and the other way round.

    A default declared in two places drifts silently: the code keeps working off
    its own value while the template a user copied says something else, and the
    disagreement only surfaces as a result nobody can explain. Comparing the two
    declarations is the only thing that catches it, so it runs on every doctor.
    """
    here = os.path.dirname(os.path.abspath(__file__))
    tmpl = os.path.join(here, "..", "templates", "book.toml")
    try:
        import tomllib
        documented = tomllib.load(open(tmpl, "rb"))
        spec = importlib.util.spec_from_file_location(
            "b2a_analyse_defaults", os.path.join(here, "analyse.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        declared = mod.DEFAULTS
    except Exception as e:
        rep.add(WARN, "config defaults", f"could not be compared: {e}")
        return

    # An option the template shows commented out — `# method = "headings"` — is
    # documented on purpose: it is off by default and the line is there to be
    # uncommented. Reading only the parsed toml would call every one of those
    # undocumented, so the raw text is checked too.
    raw = open(tmpl, encoding="utf-8").read()
    shown = set(re.findall(r"^\s*#?\s*([A-Za-z_]+)\s*=", raw, re.M))

    missing, extra = [], []
    for section, opts in declared.items():
        for key in opts:
            if key not in (documented.get(section) or {}) and key not in shown:
                missing.append(f"{section}.{key}")
    for section, opts in documented.items():
        if section not in declared or not isinstance(opts, dict):
            continue
        for key in opts:
            if key not in declared[section]:
                extra.append(f"{section}.{key}")

    if missing or extra:
        bits = []
        if missing:
            bits.append("in DEFAULTS but not in templates/book.toml: "
                        + ", ".join(sorted(missing)))
        if extra:
            bits.append("in templates/book.toml but not in DEFAULTS: "
                        + ", ".join(sorted(extra)))
        rep.add(WARN, "config defaults", "; ".join(bits))
    else:
        rep.add(OK, "config defaults", f"{sum(len(v) for v in declared.values())} "
                                       "option(s), template and code agree")


# ------------------------------------------------------------------ book checks
def check_book(rep, root):
    cfg_path = os.path.join(root, "book.toml")
    if not os.path.isfile(cfg_path):
        rep.add(BAD, "book.toml", f"not found in {root} — copy templates/book.toml")
        return
    try:
        import tomllib
        cfg = tomllib.load(open(cfg_path, "rb"))
        rep.add(OK, "book.toml", "parses")
    except Exception as e:
        rep.add(BAD, "book.toml", f"will not parse: {e}")
        return

    check_defaults_documented(rep)

    epub = (cfg.get("book", {}) or {}).get("epub", "book.epub")
    epath = epub if os.path.isabs(epub) else os.path.join(root, epub)
    if not os.path.exists(epath):
        rep.add(BAD, "epub", f"{epub} not found — [book] epub points at nothing")
    else:
        import zipfile
        try:
            with zipfile.ZipFile(epath) as z:
                n = len([x for x in z.namelist()
                         if x.lower().endswith((".xhtml", ".html", ".htm"))])
            rep.add(OK if n else BAD, "epub",
                    f"{os.path.basename(epath)}, {n} document(s)")
        except Exception as e:
            rep.add(BAD, "epub", f"{os.path.basename(epath)} is not a readable zip: {e}")

    for name, needed_by in (("profile.json", "select, process"),
                            ("state.log", "process"),
                            ("plan.tsv", "generate")):
        p = os.path.join(root, name)
        if os.path.exists(p):
            rep.add(OK, name, f"{os.path.getsize(p)} bytes")
        else:
            rep.add(WARN, name, f"not yet — produced before {needed_by}")

    # the desync the run warned about but nothing checked
    prof = os.path.join(root, "profile.json")
    if os.path.exists(prof) and os.path.getmtime(cfg_path) > os.path.getmtime(prof):
        rep.add(WARN, "profile freshness",
                "book.toml is newer than profile.json — rerun analyse if you "
                "changed levels, min_occurrences or the source settings")

    cards = os.path.join(root, "cards")
    if os.path.isdir(cards):
        import glob
        mods = glob.glob(os.path.join(cards, "**", "*.py"), recursive=True)
        stale = [m for m in mods if "Etymology" in open(m, encoding="utf-8").read()
                 or "Examples_RU" in open(m, encoding="utf-8").read()]
        rep.add(OK if not stale else WARN, "cards/",
                f"{len(mods)} module(s)" + (f", {len(stale)} carry removed fields"
                                            if stale else ""))

    # Verification is the one stage that can stop a build for a reason that is
    # not a defect in the toolchain, so say where it stands before the build
    # says it for you.
    if os.path.isdir(cards):
        try:
            vf = _load("verify")
            ci = _load("cards_io")
            loaded = ci.load_cards(cards)
            unver = vf.pending(loaded, root)
            blocked = [c for c in loaded
                       if vf.blocking(vf.load_store(
                           vf.store_path(root, vf.slice_of(c))), c)]
            if blocked:
                rep.add(BAD, "verification",
                        f"{len(blocked)} card(s) block the build — "
                        f"verify.py --status to see them")
            elif unver:
                rep.add(WARN, "verification",
                        f"{len(unver)} of {len(loaded)} card(s) not yet checked")
            else:
                rep.add(OK, "verification", f"all {len(loaded)} card(s) checked")
        except Exception as e:
            rep.add(WARN, "verification", f"could not read verdicts: {type(e).__name__}: {e}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--book", nargs="?", const=".", metavar="DIR",
                    help="also check a book directory")
    a = ap.parse_args()

    rep = Report()
    print("toolchain")
    check_python(rep)
    check_interpreter(rep)
    check_deps(rep)
    check_spacy_model(rep)
    check_data(rep)
    check_transcription(rep)
    if a.book:
        rep.add(OK, "—", "")
        check_book(rep, a.book)
    rep.print()

    if rep.fatal:
        if rep.dep_fatal:
            print(f"\n{rep.fatal} blocking problem(s). To install everything at once:\n")
            print(f"    pip install -r {os.path.join(ROOT, 'requirements.txt')}")
            print("    python -m spacy download en_core_web_sm\n")
        else:
            # None of the blocking rows are a missing package, so the pip/spaCy
            # remedy above would be misleading here — e.g. a verification block
            # is a real finding against the card text, not a dependency gap.
            print(f"\n{rep.fatal} blocking problem(s), not a missing dependency:\n")
            for status, what, detail in rep.rows:
                if status == BAD:
                    print(f"    {what}: {detail}")
            print()
        return 1
    if rep.warned:
        print(f"\n{rep.warned} note(s), nothing blocking.")
    else:
        print("\nall clear.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
