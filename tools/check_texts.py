#!/usr/bin/env python3
"""Are all texts translated, and with the same placeholders? Prints what is missing."""
import ast, glob, json, os, re, sys
os.chdir(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
used = []
for f in sorted(glob.glob("monterra_cleaner/*.py")):
    for n in ast.walk(ast.parse(open(f, encoding="utf-8").read())):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ("_", "many"):
            used += [a.value for a in n.args[:1 if n.func.id == "_" else 2] if isinstance(a, ast.Constant)]
sys.path.insert(0, ".")
from monterra_cleaner.scan import PROGRAMS  # noqa: E402
used += [p[2] for p in PROGRAMS.values()]
used, bad = list(dict.fromkeys(used)), 0
for lang in ("de", "es"):
    p = f"monterra_cleaner/lang/{lang}.json"
    t = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}
    marks = lambda s: re.findall(r"%[sd]", s)
    for u in used:
        if u not in t or marks(t[u]) != marks(u):
            print(lang, "missing:", u); bad += 1
    for u in set(t) - set(used):
        print(lang, "unused:", u); bad += 1
sys.exit(bool(bad))
