# Monterra Cleaner – the only place where something is removed or changed
# License: GPL-3.0-or-later
#
# Every path goes through check() directly before it is touched. The rules are positive: only what
# lies below one of the ROOTS may go, never a root itself, never a folder other programs share.
import os
import re
import shutil
import stat
import time

from gi.repository import Gio, GLib

HOME = os.path.expanduser("~")
DATA = os.path.join(HOME, ".local/share")
CONFIG = os.path.join(HOME, ".config")
CACHE = os.path.join(HOME, ".cache")
OWN = os.path.join(DATA, "monterra-cleaner-log")         # protocol and copies of changed files

ROOTS = (".cache", ".config", ".local/share", ".local/bin", ".icons", ".themes", ".cinnamon/configs", ".var/app")
SEASONS = re.compile(r"Monterra-(Spring|Summer|Autumn|Winter)-(Light|Dark)\.jpg")
SINGLE_FILES = (".xsession-errors.old", "monterra-installer.log")
# never removed themselves, and nothing that contains them
SHARED = (
    ".config/cinnamon/spices", ".config/autostart", ".config/systemd/user", ".config/dconf", ".config/gtk-3.0",
    ".config/gtk-4.0", ".config/mimeapps.list", ".config/mozilla", ".config/nemo", ".config/user-dirs.dirs",
    ".local/share/applications", ".local/share/dbus-1/services", ".local/share/keyrings", ".local/share/nemo",
    ".local/share/Trash/files", ".local/share/Trash/info", ".local/share/flatpak", ".local/share/gvfs-metadata",
    ".local/share/icons/hicolor", ".local/share/themes", ".local/share/fonts",
    ".local/share/cinnamon/applets", ".local/share/cinnamon/desklets", ".local/share/cinnamon/extensions",
    ".cache/mozilla/firefox", ".cache/thumbnails",
)
# nothing inside may be touched either
LOCKED = (".config/dconf", ".local/share/keyrings", ".local/share/gvfs-metadata", ".local/share/flatpak", ".cache/dconf",
          ".local/share/monterra-cleaner", ".local/share/monterra-cleaner-log", ".config/mozilla", ".local/share/evolution", ".config/evolution")


class Refused(Exception):
    pass


def mounts():
    """mount points, read from the kernel – never by asking a drive that may not answer"""
    out = set()
    try:
        with open("/proc/self/mounts", encoding="utf-8", errors="surrogateescape") as f:
            for line in f:
                part = line.split(" ")
                if len(part) > 2:
                    out.add(re.sub(r"\\([0-7]{3})", lambda m: chr(int(m.group(1), 8)), part[1]))
    except OSError:
        pass
    return out


def _flatpak_leftover(path, rel):
    """In Flatpak's own folder only the permissions of a single program and links into the void may go."""
    base = ".local/share/flatpak/"
    if os.path.dirname(rel) == base + "overrides":
        return os.path.basename(rel).count(".") >= 2 and not os.path.isdir(path)
    return rel.startswith(base + "exports/") and os.path.islink(path) and not os.path.exists(path)


def seasons_folder():
    """<Pictures>/Monterra Seasons – None if the pictures are not on the disk of the home folder"""
    pictures = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_PICTURES)
    if not pictures or not pictures.startswith(HOME + "/") or any(
            m.startswith(HOME + "/") and (pictures + "/").startswith(m + "/") for m in mounts()):
        return None
    return os.path.join(pictures, "Monterra Seasons")


def _seasons_leftover(path):
    """The only thing outside of the folders for settings: the eight pictures by their exact names."""
    folder = seasons_folder()
    if path == folder:
        try:
            names = os.listdir(folder)
        except OSError:
            return False
        return not os.path.islink(folder) and bool(names) and all(map(SEASONS.fullmatch, names))
    return os.path.dirname(path) == folder and bool(SEASONS.fullmatch(os.path.basename(path)))


def check(path):
    """Raises Refused unless the path may be removed."""
    if not isinstance(path, str) or not os.path.isabs(path) or os.path.normpath(path) != path or "\0" in path:
        raise Refused("not a plain absolute path")
    if not path.startswith(HOME + "/"):
        raise Refused("outside of the home folder")
    rel = path[len(HOME) + 1:]
    if rel not in SINGLE_FILES and not _seasons_leftover(path):
        if not any(rel.startswith(r + "/") for r in ROOTS):
            raise Refused("not in a folder for settings, data or caches")
        for s in SHARED:
            if s == rel or s.startswith(rel + "/"):
                raise Refused("shared folder")
        for s in LOCKED:
            if (rel == s or rel.startswith(s + "/")) and not _flatpak_leftover(path, rel):
                raise Refused("protected")
    # a parent that is a link leads somewhere else
    if os.path.realpath(os.path.dirname(path)) != os.path.normpath(os.path.join(os.path.realpath(HOME), os.path.dirname(rel))):
        raise Refused("a parent folder is a link")
    if any(m == path or m.startswith(path + "/") for m in mounts()):
        raise Refused("a drive is mounted there")


def allowed(path):
    try:
        check(path)
        return True
    except Refused:
        return False


def size(paths):
    """Space on the disk; hard links count once, links are not followed, other file systems are left out."""
    total, seen = 0, set()

    def add(st):
        nonlocal total
        if st.st_nlink > 1 and not stat.S_ISDIR(st.st_mode):
            if (st.st_dev, st.st_ino) in seen:
                return
            seen.add((st.st_dev, st.st_ino))
        total += st.st_blocks * 512

    for p in paths:
        try:
            top = os.lstat(p)
        except OSError:
            continue
        add(top)
        if not stat.S_ISDIR(top.st_mode):
            continue
        todo = [p]
        while todo:
            try:
                with os.scandir(todo.pop()) as it:
                    for e in it:
                        try:
                            st = e.stat(follow_symlinks=False)
                        except OSError:
                            continue
                        add(st)
                        if stat.S_ISDIR(st.st_mode) and st.st_dev == top.st_dev:
                            todo.append(e.path)
            except OSError:
                pass
    return total


def remove(path, forever):
    """forever=False: into the trash, where the file manager can put it back"""
    check(path)
    if not os.path.lexists(path):
        return
    if not forever:
        Gio.File.new_for_path(path).trash(None)        # raises GLib.Error; never falls back to deleting
    elif os.path.isdir(path) and not os.path.islink(path):
        for folder, _dirs, _files in os.walk(path):    # read-only folders cannot be emptied otherwise
            if not os.access(folder, os.W_OK | os.X_OK):
                os.chmod(folder, 0o700)
        shutil.rmtree(path)                            # does not follow links
    else:
        os.unlink(path)


# ------------------------------------------------------------------ protocol, copies
def _stamp():
    return time.strftime("%Y-%m-%d_%H-%M-%S")


RUN = _stamp()


def log(text):
    try:
        os.makedirs(OWN, mode=0o700, exist_ok=True)
        name = os.path.join(OWN, "log.txt")
        if os.path.exists(name) and os.path.getsize(name) > 500_000:
            os.replace(name, name + ".old")
        with open(name, "a", encoding="utf-8", errors="replace") as f:
            f.write("%s  %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), text))
    except OSError:
        pass


def keep_copy(name, text):
    folder = os.path.join(OWN, "copies", RUN)
    os.makedirs(folder, mode=0o700, exist_ok=True)
    target, n = os.path.join(folder, name), 2
    while os.path.exists(target):
        target, n = os.path.join(folder, "%d-%s" % (n, name)), n + 1
    with open(target, "w", encoding="utf-8", errors="surrogateescape") as f:
        f.write(text)
    older = sorted(os.listdir(os.path.dirname(folder)))[:-10]
    for o in older:
        shutil.rmtree(os.path.join(os.path.dirname(folder), o), ignore_errors=True)


def read(path):
    try:
        with open(path, encoding="utf-8", errors="surrogateescape", newline="") as f:
            return f.read()
    except OSError:
        return ""


def rewrite(path, new):
    """Change a text file: copy of the old one first, then exchange it in one step."""
    old = read(path)
    if new == old:
        return
    path = os.path.realpath(path)
    if not path.startswith(os.path.realpath(HOME) + "/"):
        raise Refused("outside of the home folder")
    keep_copy(os.path.basename(path), old)
    mode = stat.S_IMODE(os.stat(path).st_mode)
    tmp = path + ".monterra-new"
    with open(tmp, "w", encoding="utf-8", errors="surrogateescape", newline="") as f:
        f.write(new)
    os.chmod(tmp, mode)
    os.replace(tmp, path)


# ------------------------------------------------------------------ settings of Cinnamon
def cinnamon():
    src = Gio.SettingsSchemaSource.get_default()
    return Gio.Settings.new("org.cinnamon") if src and src.lookup("org.cinnamon", True) else None


def get_list(key):
    g = cinnamon()
    return g.get_strv(key) if g and key in g.list_keys() else []


def set_list(key, new):
    g = cinnamon()
    old = g.get_strv(key)
    if new == old:
        return
    keep_copy("org.cinnamon." + key + ".txt", GLib.Variant("as", old).print_(True) + "\n")
    if not g.set_strv(key, new):
        raise Refused("the setting is locked")
    Gio.Settings.sync()
