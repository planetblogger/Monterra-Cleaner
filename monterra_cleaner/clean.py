# Monterra Cleaner – works through the chosen items
# License: GPL-3.0-or-later
import shutil
import subprocess

from gi.repository import GLib

from . import safe
from .scan import scan
from .texts import _

ROOT = ["pkexec", "/bin/sh", "-c"]             # fixed commands only – no file of the user runs as root


class Result:
    def __init__(self):
        self.freed = 0                         # really free now
        self.trashed = 0                       # still in the trash
        self.done = []                         # ids
        self.errors = []                       # (title, reason)
        self.cancelled = False                 # password not given


def root_script(items):
    lines = ["export PATH=/usr/sbin:/usr/bin:/sbin:/bin LC_ALL=C DEBIAN_FRONTEND=noninteractive", "exec </dev/null"]
    for n, i in enumerate(items):
        lines.append("ok=1")
        lines += ["{ %s\n} || ok=0" % c for c in i.root]
        lines.append('echo "@@%d $ok"' % n)
    return "\n".join(lines) + "\n"


def clean(shown, step=lambda title, part: None):
    """shown: the ticked items as the window has them. Everything is searched again first; removed is only
    what was shown and is still a leftover."""
    res = Result()
    now = {i.id: i for i in scan()}
    work = []
    for old in shown:
        new = now.get(old.id)
        if not new:
            continue                           # gone, or installed again in the meantime
        if new.busy:
            res.errors.append((new.title, new.busy))
            continue
        new.paths = [p for p in new.paths if p in set(old.paths)]
        if set(new.details) - set(old.details):
            res.errors.append((new.title, _("Has changed since the search – please search again")))
            continue
        work.append(new)
    work.sort(key=lambda i: i.id != "trash")   # empty the trash first: what goes there now shall stay there
    user = [i for i in work if i.paths or i.edits]
    root = [i for i in work if i.root]
    total = max(1, len(work))
    for n, i in enumerate(user):
        step(i.title, n / total)
        ok = True
        for e in i.edits:                      # first the entries, then the files they point to
            try:
                e.run()
                safe.log("changed: %s (%s)" % (e.text, i.id))
            except (OSError, GLib.Error, safe.Refused, subprocess.SubprocessError, AttributeError) as err:
                ok = False
                res.errors.append((e.text, str(err)))
        before = safe.size(i.paths)            # all at once: files that are linked to each other count once
        for p in i.paths:
            try:
                safe.remove(p, i.forever)
            except (OSError, GLib.Error, safe.Refused, shutil.Error) as err:
                ok = False
                res.errors.append((p, getattr(err, "message", None) or str(err)))
                safe.log("NOT removed: %s – %s" % (p, err))
            else:
                safe.log(("deleted: " if i.forever else "to the trash: ") + p)
        gone = max(0, before - safe.size(i.paths))
        if i.forever:
            res.freed += gone or (i.size if ok and not i.paths else 0)
        else:
            res.trashed += gone
        if ok:
            res.done.append(i.id)
    if root:
        step(_("System files – please enter your password"), len(user) / total)
        run_root(root, res)
    step("", 1.0)
    return res


def run_root(items, res):
    try:
        p = subprocess.run(ROOT + [root_script(items)], capture_output=True, text=True, errors="replace", check=False)
    except OSError as e:
        res.errors.append((_("System files"), str(e)))
        return
    if p.returncode in (126, 127) and "@@" not in p.stdout:
        res.cancelled = True
        safe.log("system files: no permission")
        return
    marks = dict(line[2:].split(" ") for line in p.stdout.splitlines() if line.startswith("@@"))
    for n, i in enumerate(items):
        if marks.get(str(n)) == "1":
            res.done.append(i.id)
            res.freed += i.size
            safe.log("system: %s: %s" % (i.id, ", ".join(i.details)))
        else:
            reason = "\n".join((p.stderr.strip() or p.stdout.strip()).splitlines()[-3:])
            res.errors.append((i.title, reason))
            safe.log("system: %s failed: %s" % (i.id, p.stderr.strip()[-800:]))
