# Monterra Cleaner – start and command line
# License: GPL-3.0-or-later
import os
import sys

from . import VERSION
from .safe import HOME
from .texts import _, fmt_size


def print_list():
    """--list: show what the window would show, change nothing"""
    from .scan import scan
    group = None
    items = scan(lambda e: print("!", e, file=sys.stderr))
    for i in items:
        if i.group != group:
            group = i.group
            print("\n" + group_name(group))
        print("  [%s] %s  %s" % ("x" if i.ticked else " ", i.title, fmt_size(i.size) if i.size else ""))
        for d in what(i):
            print("        " + d)
    if not items:
        print(_("Nothing to clean up"))
    return 0


def group_name(key):
    return {"monterra": _("Monterra leftovers"), "apps": _("Removed programs"), "cache": _("Caches and trash"),
            "flatpak": "Flatpak", "system": _("System")}[key]


def what(item):
    short = [("~" + p[len(HOME):]) if p.startswith(HOME + "/") else p for p in item.paths
             if "/.local/share/Trash/info/" not in p]                   # only notes about the files themselves
    return [e.text for e in item.edits] + short + item.details


def main():
    if "--version" in sys.argv:
        print("Monterra Cleaner", VERSION)
        return 0
    if "--help" in sys.argv or "-h" in sys.argv:
        print("monterra-cleaner [--list | --version]\n  --list   " + _("show all leftovers in the terminal, change nothing"))
        return 0
    if os.getuid() == 0:
        print(_("Please start Monterra Cleaner without sudo – it asks for the password itself when needed."), file=sys.stderr)
        return 1
    if "--list" in sys.argv:
        return print_list()
    from .window import run
    return run()
