"""The scripts directory must never win against the standard library.

Python puts a script's own directory at sys.path[0]. scripts/select.py shadows
the stdlib `select`, which genanki reaches through cached_property, asyncio,
socket and selectors — so the documented build command died with
`AttributeError: module 'select' has no attribute 'select'`. Renaming the file
would fix that one collision and leave the mechanism; these tests pin the
mechanism.
"""
import glob, os, re, subprocess, sys, unittest

from _util import SCRIPTS

# Stages need these but verification must not: doctor.py lists them as
# per-stage, optional dependencies, and test_cards_io.py already promises the
# suite runs on a machine that has never installed genanki. A subprocess that
# dies because one of these is absent failed for a reason this task did not
# create and is not the bug this file exists to catch, so it is skipped
# rather than counted as red or silently counted as green.
OPTIONAL_DEPS = {"genanki", "spacy", "wordfreq", "cmudict"}

# The *last* line of an uncaught-exception traceback is always
# "ExceptionType: message", and nothing else produces that shape at the end of
# stderr. A ModuleNotFoundError there means the import machinery gave up before
# any user code ran.
#
# Shadowing a plain module, as scripts/select.py does, never looks like that: the
# module is found, it is simply the wrong one, and the failure surfaces later as
# a missing attribute. Shadowing a *package* can raise ModuleNotFoundError —
# a hypothetical scripts/email.py would make `import email.mime` fail — but that
# message names a dotted path and carries a trailing clause ("; 'email' is not a
# package"), so it matches neither the `\w+` group nor the anchored end.
#
# The guarantee therefore rests on the pattern's shape rather than on shadowing
# never producing this exception class, and on the allowlist below holding only
# names no script in this directory uses. Widen either and re-derive the claim.
_MODULE_NOT_FOUND = re.compile(r"^ModuleNotFoundError: No module named '(\w+)'$")


def missing_optional_dependency(stderr):
    """Name of the missing optional dependency, or None if stderr's last line
    isn't that exact shape."""
    lines = stderr.strip().splitlines()
    if not lines:
        return None
    m = _MODULE_NOT_FOUND.match(lines[-1])
    if m and m.group(1) in OPTIONAL_DEPS:
        return m.group(1)
    return None


def entry_points():
    out = []
    for p in sorted(glob.glob(os.path.join(SCRIPTS, "*.py"))):
        with open(p, encoding="utf-8") as fh:
            if '__name__ == "__main__"' in fh.read():
                out.append(p)
    return out


class TestNoShadowing(unittest.TestCase):
    def test_there_is_at_least_one_entry_point(self):
        self.assertTrue(entry_points(), "found no scripts to check — the glob is wrong")

    def test_entry_points_do_not_let_their_directory_shadow_stdlib(self):
        """Run each entry point's module-level code and check `select` resolves
        to the standard library, not to scripts/select.py."""
        for path in entry_points():
            with self.subTest(script=os.path.basename(path)):
                code = (
                    "import runpy, sys\n"
                    f"sys.argv = [{path!r}, '--help']\n"
                    "try:\n"
                    f"    runpy.run_path({path!r}, run_name='__not_main__')\n"
                    "except SystemExit:\n"
                    "    pass\n"
                    "import select\n"
                    "assert hasattr(select, 'select'), (\n"
                    "    'stdlib select was shadowed after importing ' + "
                    f"{os.path.basename(path)!r})\n")
                r = subprocess.run([sys.executable, "-c", code],
                                   cwd=SCRIPTS, capture_output=True, text=True)
                if r.returncode != 0:
                    missing = missing_optional_dependency(r.stderr)
                    if missing is not None:
                        self.skipTest(
                            f"{os.path.basename(path)} needs optional dependency "
                            f"{missing!r}, not installed here — not a shadowing failure")
                self.assertEqual(r.returncode, 0, r.stderr)
