"""The scripts directory must never win against the standard library.

Python puts a script's own directory at sys.path[0]. scripts/select.py shadows
the stdlib `select`, which genanki reaches through cached_property, asyncio,
socket and selectors — so the documented build command died with
`AttributeError: module 'select' has no attribute 'select'`. Renaming the file
would fix that one collision and leave the mechanism; these tests pin the
mechanism.
"""
import glob, os, subprocess, sys, unittest

from _util import SCRIPTS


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
                self.assertEqual(r.returncode, 0, r.stderr)
