"""Load a book2anki script by path, the way build_deck._load does.

The scripts are not a package and are not importable by name; they find their
siblings with importlib. Tests do the same rather than adding __init__.py files
that would change how the scripts are shipped.
"""
import importlib.util, os, sys

PLUGIN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(PLUGIN, "scripts")


def load(name):
    sp = importlib.util.spec_from_file_location(name, os.path.join(SCRIPTS, name + ".py"))
    m = importlib.util.module_from_spec(sp)
    sys.modules.setdefault(name, m)
    sp.loader.exec_module(m)
    return m


def read(*parts):
    with open(os.path.join(PLUGIN, *parts), encoding="utf-8") as fh:
        return fh.read()
