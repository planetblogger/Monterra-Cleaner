# Monterra Cleaner – language
import json
import os

from gi.repository import GLib

HERE = os.path.dirname(os.path.realpath(__file__))


def _language():
    for name in GLib.get_language_names():
        if name[:2] in ("de", "es", "en"):
            return name[:2]
        if name == "C":
            break
    return "en"


LANG = _language()
_TEXTS = {}
if LANG != "en":
    try:
        with open(os.path.join(HERE, "lang", LANG + ".json"), encoding="utf-8") as f:
            _TEXTS = json.load(f)
    except (OSError, ValueError):
        pass


def _(s):
    return _TEXTS.get(s) or s


def many(one, more, n):
    return _(one if n == 1 else more) % n


def fmt_size(n):
    return GLib.format_size(n).replace(" ", "\u00a0")
