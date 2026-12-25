# Monterra Cleaner – finds leftovers; changes nothing
# License: GPL-3.0-or-later
#
# Ticked from the start is only what belongs to a removed Monterra program or what programs build
# again by themselves. Everything that could be somebody's own work is marked as personal.
import glob
import os
import re
import shlex
import shutil
import subprocess
import time

from . import safe
from .safe import CACHE, CONFIG, DATA, HOME
from .texts import _

BIN = os.path.join(HOME, ".local/bin")
APPS = os.path.join(DATA, "applications")
SPICES = os.path.join(CONFIG, "cinnamon/spices")
OLD_SPICES = os.path.join(HOME, ".cinnamon/configs")
HICOLOR = os.path.join(DATA, "icons/hicolor")
LOCALE = os.path.join(DATA, "locale")
SYSTEM = ""                                    # only the tests put something in front of /usr, /etc, /var
XLET_KINDS = ("applets", "desklets", "extensions", "search_providers")
DAY = 86400


class Edit:
    """A change in a file or setting that stays; run() does it."""

    def __init__(self, text, run):
        self.text, self.run = text, run


class Item:
    """One line in the window."""

    def __init__(self, id, group, icon, title, text="", paths=(), edits=(), forever=False, ticked=False,
                 personal=False, root=(), size=None, details=(), busy=None):
        self.id, self.group, self.icon, self.title, self.text = id, group, icon, title, text
        self.paths = [p for p in dict.fromkeys(paths) if safe.allowed(p) and os.path.lexists(p)]
        self.edits = list(edits)
        self.forever, self.personal, self.busy = forever, personal, busy
        self.ticked = ticked and not personal and not busy
        self.root = list(root)                 # fixed shell commands, run together with one password
        self.details = list(details)           # shown for things that are not in paths
        self.size = safe.size(self.paths) if size is None else size

    def __bool__(self):
        return bool(self.paths or self.edits or self.root)


# ------------------------------------------------------------------ helpers
def ls(folder):
    try:
        return sorted(os.path.join(folder, n) for n in os.listdir(folder))
    except OSError:
        return []


def processes():
    """command lines of my own running programs"""
    out = []
    for d in glob.glob("/proc/[0-9]*"):
        try:
            if os.stat(d).st_uid == os.getuid() and int(d[6:]) != os.getpid():
                with open(d + "/cmdline", "rb") as f:
                    out.append([a.decode("utf-8", "replace") for a in f.read().split(b"\0") if a])
        except OSError:
            pass
    return out


class State:
    """Everything one search needs to know, read once."""

    def __init__(self):
        self.procs = processes()
        self.programs = {os.path.basename(a[0]) for a in self.procs if a}
        self.lists = {k: safe.get_list(k) for k in ("enabled-applets", "enabled-desklets", "enabled-extensions",
                                                    "favorite-apps")}
        self.starters = {p: safe.read(p) for p in ls(APPS) if p.endswith(".desktop")}

    def running_script(self, name):
        return any(os.path.basename(x) == name for a in self.procs for x in a[:3])

    def icon_used(self, icon):
        return any(re.search(r"^Icon=" + re.escape(icon) + r"\s*$", t, re.M) for t in self.starters.values())


def xlet_installed(uuid):
    return any(os.path.exists(os.path.join(base, kind, uuid, "metadata.json"))
               for base in (os.path.join(DATA, "cinnamon"), SYSTEM + "/usr/share/cinnamon") for kind in XLET_KINDS)


def without_programs(text, ids):
    """mimeapps.list without some programs; every other line stays as it is"""
    out = []
    for line in text.splitlines(True):
        body = line.rstrip("\r\n")
        if "=" in body and not body.lstrip().startswith(("#", "[")) and any(i in body for i in ids):
            key, value = body.split("=", 1)
            old = [x for x in value.split(";") if x.strip()]
            left = [x for x in old if x.strip() not in ids]
            if len(left) != len(old):
                if left:
                    out.append(key + "=" + ";".join(left) + ";" + line[len(body):])
                continue
        out.append(line)
    return "".join(out)


def mime_edits(ids):
    out = []
    for f in (os.path.join(CONFIG, "mimeapps.list"), os.path.join(APPS, "mimeapps.list")):
        t = safe.read(f)
        if t and without_programs(t, ids) != t:
            out.append(Edit(_("Entry in the list of default programs"),
                            lambda f=f: safe.rewrite(f, without_programs(safe.read(f), ids))))
    return out


def list_uuid(key, entry):
    part = entry.split(":")
    return part[3] if key == "enabled-applets" and len(part) > 3 else part[0].lstrip("!")


def xlet_edits(state, uuid):
    out = []
    for key in ("enabled-applets", "enabled-desklets", "enabled-extensions"):
        if any(list_uuid(key, e) == uuid for e in state.lists[key]):
            out.append(Edit(_("Entry in the settings of the desktop"),
                            lambda key=key: safe.set_list(key, [e for e in safe.get_list(key) if list_uuid(key, e) != uuid])))
    return out


def favorite_edits(state, old, new=None):
    """pinned to the panel or dock"""
    if old not in state.lists["favorite-apps"]:
        return []

    def run():
        now = safe.get_list("favorite-apps")
        safe.set_list("favorite-apps", [x for x in ((new if new and new not in now else None) if e == old else e
                                                    for e in now) if x])
    return [Edit(_("Pinned icon in the dock"), run)]


# ------------------------------------------------------------------ Monterra
XLETS = {                                      # uuid: name, icon, folder with own data, further leftovers
    "monterra-weather@monterra": ("Monterra Weather", "widget", None, [".cache/monterra-weather"]),
    "monterra-todo@monterra": ("Monterra To-Do", "widget", "monterra-todo", []),
    "monterra-notes@monterra": ("Monterra Notes", "widget", "monterra-notes", []),
    "monterra-clock@monterra": ("Monterra Clock", "widget", None, []),
    "monterra-media@monterra": ("Monterra Media Reminder", "widget", "monterra-media", []),
    "monterra-dock@monterra": ("Monterra Dock", "extension", None, [".config/monterra-dock-panels.txt"]),
    "monterra-menubar@monterra": ("Monterra Menubar", "extension", None, []),
    "monterra-window-shadows@monterra": ("Monterra Window Shadows", "extension", None, []),
    "monterra-window-size@monterra": ("Monterra Window Size", "extension", None,
                                      [".config/monterra/fenstergroessen.json"]),
}
REPLACED = {"monterra-fenstergroesse@monterra": "monterra-window-size@monterra",      # names up to 1.1
            "monterra-fenster@monterra": "monterra-window-shadows@monterra"}
UUID = re.compile(r"monterra-[\w-]+@monterra")


def app_paths(name, icons=True):
    p = [os.path.join(DATA, name), os.path.join(DATA, name + ".new"), os.path.join(CONFIG, name), os.path.join(CACHE, name),
         os.path.join(BIN, name), os.path.join(APPS, name + ".desktop")]
    return p + (glob.glob(HICOLOR + "/*/apps/" + name + ".*") if icons else [])


def monterra_programs(state):
    # Monterra Files
    if not os.path.isfile(DATA + "/monterra-files/monterra-files.py") and not state.running_script("monterra-files.py"):
        paths = app_paths("monterra-files")
        service = DATA + "/dbus-1/services/org.freedesktop.FileManager1.service"
        if "monterra-files" in safe.read(service):              # never somebody else's
            paths.append(service)
        blur = "monterra-files-blur@monterra"
        paths += xlet_paths(blur) + [DATA + "/cinnamon/extensions/" + blur]
        yield Item("monterra-files", "monterra", "files", "Monterra Files", _("Removed file manager"), paths,
                   mime_edits(["monterra-files.desktop"]) + xlet_edits(state, blur)
                   + favorite_edits(state, "monterra-files.desktop", "nemo.desktop"), ticked=True)
    # Monterra Disc Player
    if not os.path.isfile(DATA + "/monterra-disc-player/monterra-disc-player.py") \
            and not state.running_script("monterra-disc-player.py"):
        yield Item("monterra-disc-player", "monterra", "disc", "Monterra Disc Player", _("Removed DVD and Blu-ray player"),
                   app_paths("monterra-disc-player"),
                   mime_edits(["monterra-disc-player.desktop"]) + favorite_edits(state, "monterra-disc-player.desktop"),
                   ticked=True)
    # its former name; no version uses these files any more
    if not state.running_script("monterra-player.py"):
        yield Item("monterra-player", "monterra", "disc", "Monterra Player", _("Former name of Monterra Disc Player"),
                   app_paths("monterra-player"),
                   mime_edits(["monterra-player.desktop"]) + favorite_edits(state, "monterra-player.desktop"), ticked=True)


def xlet_paths(uuid):
    return ([os.path.join(SPICES, uuid), os.path.join(OLD_SPICES, uuid)]
            + glob.glob(LOCALE + "/*/LC_MESSAGES/" + uuid + ".mo") + glob.glob(LOCALE + "/*/LC_MESSAGES/" + uuid + ".*.mo"))


def monterra_xlets(state):
    found = set(XLETS) | set(REPLACED)
    for p in ls(SPICES) + ls(OLD_SPICES):
        found.add(os.path.basename(p))
    for p in glob.glob(LOCALE + "/*/LC_MESSAGES/monterra-*@monterra*.mo"):
        found.add(re.sub(r"(@monterra).*", r"\1", os.path.basename(p)))
    for key in ("enabled-applets", "enabled-desklets", "enabled-extensions"):
        found |= {list_uuid(key, e) for e in state.lists[key]}
    for uuid in sorted(u for u in found if UUID.fullmatch(u) and u != "monterra-files-blur@monterra"):
        name, icon, own, more = XLETS.get(uuid, (uuid.split("@")[0].replace("-", " ").title(), "extension", None, []))
        here = xlet_installed(uuid)
        paths, text = [], _("Removed widget") if icon == "widget" else _("Removed extension of the desktop")
        if uuid in REPLACED and here and xlet_installed(REPLACED[uuid]):      # both there: the old one is left over
            paths, here = [DATA + "/cinnamon/extensions/" + uuid], False
            text = _("Replaced by a newer version")
        if not here:
            yield Item(uuid, "monterra", icon, name, text, paths + xlet_paths(uuid) + [os.path.join(HOME, m) for m in more],
                       xlet_edits(state, uuid), ticked=True)
        if own:
            folder = os.path.join(DATA, own)
            if not here:
                yield Item(uuid + ":own", "monterra", "personal", _("%s: your entries") % name,
                           _("Your own lists or notes – they come back when you install the widget again"), [folder],
                           personal=True)
            else:
                yield Item(uuid + ":old", "monterra", "personal", _("%s: copies of removed lists") % name,
                           _("Kept when a widget was taken off the desktop, older than 30 days"),
                           [p for p in glob.glob(folder + "/*-removed-*.json") if age(p) > 30], personal=True)


GTK4_BLOCK = re.compile(r"\n*/\* monterra-gtk4 – Anfang.*?/\* monterra-gtk4 – Ende \*/\n?", re.S)
SETTINGS_MARK = "Monterra – Starter für Cinnamons Systemeinstellungen"


# what gtk4_apps.py writes: allowed while Monterra is there – and forbidden (!) after its own removal, which
# keeps every other theme from Flatpak programs
FLATPAK_RIGHTS = ({"~/.themes:ro", "~/.icons:ro", "xdg-config/gtk-4.0:ro", "xdg-config/gtk-3.0:ro"},
                  {"!~/.themes", "!~/.icons", "!xdg-config/gtk-4.0", "!xdg-config/gtk-3.0"})


def without_flatpak_rights(text):
    """takes both back – only if all four are there, exactly as Monterra wrote them"""
    def line(m):
        have = [x for x in m.group(1).split(";") if x]
        ours = next((r for r in FLATPAK_RIGHTS if r <= set(have)), None)
        if not ours:
            return m.group(0)
        left = [x for x in have if x not in ours]
        return "filesystems=" + ";".join(left) + ";\n" if left else ""
    return re.sub(r"^filesystems=(.*)(?:\n|$)", line, text, flags=re.M)


def theme_installed():
    if any(os.path.isdir(os.path.join(HOME, p)) for p in (".themes/Monterra", ".icons/Monterra")):
        return True
    src = safe.Gio.SettingsSchemaSource.get_default()
    for schema, keys, folder in (("org.cinnamon.desktop.interface", ("gtk-theme",), ".themes"),
                                 ("org.cinnamon.desktop.interface", ("icon-theme", "cursor-theme"), ".icons"),
                                 ("org.cinnamon.desktop.wm.preferences", ("theme",), ".themes"),
                                 ("org.cinnamon.theme", ("name",), ".themes")):
        s = src.lookup(schema, True) if src else None
        for k in keys:
            if s and s.has_key(k):
                v = safe.Gio.Settings.new(schema).get_string(k)
                if v.startswith("Monterra") and os.path.isdir(os.path.join(HOME, folder, v)):
                    return True                # a single variant is in use
    return False


def monterra_theme(state):
    if theme_installed():
        return
    paths = [p for p in ls(HOME + "/.themes") + ls(HOME + "/.icons")
             if os.path.basename(p).startswith("Monterra-") and os.path.basename(p) != "Monterra-Local"]
    paths += [os.path.join(CONFIG, n) for n in (
        "monterra-paket.conf", "monterra-buttons.conf", "monterra-buttons-side.conf", "monterra-akzent.conf",
        "monterra-sprache.conf", "monterra-firefox.conf", "monterra-thunderbird.conf",
        "autostart/monterra-accent-sync.desktop", "autostart/monterra-akzent-sync.desktop",
        "autostart/monterra-automatik.desktop", "systemd/user/monterra-automatik.path",
        "systemd/user/monterra-automatik.service", "systemd/user/default.target.wants/monterra-automatik.path")]
    if not xlet_installed("monterra-window-size@monterra"):
        paths.append(CONFIG + "/monterra")
    waiting = DATA + "/monterra/ausstehend"                    # own symbols that wait for their program
    own_symbols = bool(ls(waiting))
    paths += [p for p in ls(DATA + "/monterra") if p != waiting] if own_symbols else [DATA + "/monterra"]
    paths += [APPS + "/monterra-symbolwerkstatt.desktop", HOME + "/monterra-installer.log"]
    paths += glob.glob(HICOLOR + "/*/apps/monterra-symbolwerkstatt.png")
    web = [p for p in glob.glob(HICOLOR + "/*/apps/monterra-webapp-*.png")]
    if not any(re.search(r"^Icon=\S*monterra-webapp", t, re.M) for t in state.starters.values()):
        paths += web + [DATA + "/monterra-webapps"]            # web apps still use them otherwise
    edits = []
    css = CONFIG + "/gtk-4.0/gtk.css"
    if not os.path.islink(css) and GTK4_BLOCK.search(safe.read(css)):
        def strip_css():
            left = GTK4_BLOCK.sub("", safe.read(css)).strip("\n")
            safe.rewrite(css, left + "\n" if left else "")
        edits.append(Edit(_("Window buttons in gtk-4.0/gtk.css"), strip_css))
    starter = BIN + "/cinnamon-settings"
    if SETTINGS_MARK in safe.read(starter):
        paths.append(starter)
    entry = APPS + "/cinnamon-settings.desktop"
    text = state.starters.get(entry, "")
    if re.search(r"^X-Monterra-Starter=neu", text, re.M):
        paths.append(entry)
    elif "X-Monterra-Starter=" in text:
        def reset_entry():
            t = re.sub(r"^X-Monterra-Starter=.*\n?", "", safe.read(entry), flags=re.M)
            safe.rewrite(entry, re.sub(r"^Exec=" + re.escape(starter), "Exec=cinnamon-settings", t, flags=re.M))
        edits.append(Edit(_("Menu entry of the system settings"), reset_entry))
    rights = DATA + "/flatpak/overrides/global"
    if without_flatpak_rights(safe.read(rights)) != safe.read(rights):
        edits.append(Edit(_("Theme permission for Flatpak programs"),
                          lambda: safe.rewrite(rights, without_flatpak_rights(safe.read(rights)))))
    if os.path.lexists(CONFIG + "/systemd/user/monterra-automatik.path"):
        edits.insert(0, Edit(_("Watching for new programs"), lambda: subprocess.run(
            ["systemctl", "--user", "stop", "monterra-automatik.path", "monterra-automatik.service"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20, check=False)
            if shutil.which("systemctl") else None))
    local = HOME + "/.icons/Monterra-Local"
    made = safe.read(local + "/eigene-symbole.txt").strip()    # otherwise only symbols the setup drew by itself
    if not made:
        paths.append(local)
        edits += restore_icons(local)
    yield Item("monterra-theme", "monterra", "theme", _("Monterra theme"), _("Themes, icons and settings of the removed desktop look"),
               paths, edits, ticked=True)
    mine = ([local] if made else []) + ([DATA + "/monterra"] if own_symbols else [])
    yield Item("monterra-theme:own", "monterra", "personal", _("Monterra theme: your own icons"),
               _("Made in the Icon Workshop"), mine, restore_icons(local) if made else [], personal=True)
    yield Item("monterra-theme:backup", "monterra", "config", _("Monterra theme: your former desktop settings"),
               _("Saved before Monterra was set up, to be able to return to them"), [CONFIG + "/monterra-backup.dconf"],
               personal=True)


def restore_icons(local):
    """menu entries that point to an own symbol get their former one back"""
    out = []
    for line in safe.read(local + "/eigene-eintraege.txt").splitlines():
        path, _tab, icon = line.partition("\t")
        if icon and os.path.dirname(path) == APPS and re.search(r"^Icon=monterra-eigen-", safe.read(path), re.M):
            out.append(Edit(_("Icon in the menu entry %s") % os.path.basename(path), lambda path=path, icon=icon: safe.rewrite(
                path, re.sub(r"^Icon=monterra-eigen-.*$", lambda _m: "Icon=" + icon, safe.read(path), flags=re.M))))
    return out


def monterra_system(state):
    """copies for the login screen, the start screen and the wallpaper list; needs the password"""
    if theme_installed():
        return
    s = SYSTEM
    login = "".join(safe.read(f) for f in glob.glob(s + "/etc/lightdm/*.conf") + glob.glob(s + "/etc/lightdm/*.conf.d/*"))
    login_uses = "monterra" in login.lower()
    if login_uses or other_users():
        return                                 # someone may still see it
    found = []
    if not re.search(r"/backgrounds/monterra", background(), re.I):
        found += [s + "/usr/share/backgrounds/Monterra", s + "/usr/share/backgrounds/monterra",
                  s + "/usr/share/cinnamon-background-properties/monterra.xml"]
    found += [s + "/usr/share/themes/Monterra", *glob.glob(s + "/usr/share/themes/Monterra-Dark*"),
              s + "/usr/share/icons/Monterra", s + "/usr/share/icons/Monterra-Cursor",
              s + "/usr/share/folder-color-switcher/colors.d/Monterra.json"]
    commands = []
    splash = s + "/usr/share/plymouth/themes/monterra"
    active = os.path.realpath(s + "/usr/share/plymouth/themes/default.plymouth")
    if os.path.isdir(splash) and not active.startswith(splash) \
            and not re.search(r"^\s*Theme\s*=\s*monterra\s*$", safe.read(s + "/etc/plymouth/plymouthd.conf"), re.M):
        found.append(splash)
        commands.append("update-alternatives --remove default.plymouth /usr/share/plymouth/themes/monterra/monterra.plymouth "
                        ">/dev/null 2>&1; true")
    found = [p for p in found if os.path.lexists(p)]
    if found:
        yield Item("monterra-system", "monterra", "theme", _("Monterra files for the whole system"),
                   _("Wallpapers, login and start screen – no longer in use"), ticked=True, details=found,
                   size=safe.size(found), root=commands + ["rm -rf -- " + " ".join(map(shlex.quote, found))])


def background():
    src = safe.Gio.SettingsSchemaSource.get_default()
    if src and src.lookup("org.cinnamon.desktop.background", True):
        return safe.Gio.Settings.new("org.cinnamon.desktop.background").get_string("picture-uri")
    return ""


def other_users():
    n = 0
    for line in safe.read(SYSTEM + "/etc/passwd").splitlines():
        f = line.split(":")
        if len(f) > 6 and f[2].isdigit() and 1000 <= int(f[2]) < 60000 and int(f[2]) != os.getuid() \
                and not f[6].endswith(("nologin", "false")):
            n += 1
    return n


# ------------------------------------------------------------------ programs that are gone
def age(path):
    try:
        return (time.time() - os.lstat(path).st_mtime) / DAY
    except OSError:
        return 0


def flatpak_installed(app):
    return any(os.path.isdir(os.path.join(b, "app", app)) for b in (SYSTEM + "/var/lib/flatpak", DATA + "/flatpak"))


LOCAL_PLACES = ("/usr/", "/bin/", "/sbin/", "/opt/", "/snap/", "/var/lib/")


def program_missing(command):
    """True only if a start command surely leads nowhere. Programs on other drives may just be unplugged."""
    try:
        words = shlex.split(command)
    except ValueError:
        return False
    while words and (words[0] in ("env", "/usr/bin/env") or re.match(r"\w+=", words[0])):
        words = words[1:]
    if not words or words[0].startswith("-"):
        return False
    prog = words[0]
    if os.path.basename(prog) == "flatpak":
        apps = [w for w in words[2:] if not w.startswith("-") and w.count(".") >= 2]
        if len(words) < 3 or words[1] != "run" or not apps or ls("/etc/flatpak/installations.d"):
            return False
        return not flatpak_installed(apps[0].split("//")[0])
    if not prog.startswith("/"):
        return "/" not in prog and "%" not in prog and "$" not in prog and "~" not in prog and not shutil.which(
            prog, path=os.environ.get("PATH", "") + ":/usr/bin:/bin:/usr/sbin:/sbin:/usr/games:/usr/local/bin:/snap/bin:" + BIN)
    if not prog.startswith(LOCAL_PLACES + (HOME + "/",)):
        return False
    if any(prog.startswith(m + "/") for m in safe.mounts() if m not in ("/", "/home", "/usr", "/opt", "/var", HOME)):
        return False                           # on another drive: do not even ask it
    # below a folder that is a link, or whose upper folders are gone altogether, the drive may be missing
    up = os.path.dirname(prog)
    while not os.path.lexists(up):
        up = os.path.dirname(up)
    if os.path.realpath(up) != up and not os.path.realpath(up).startswith("/usr/"):
        return False
    return not os.path.lexists(prog)


def starter_command(text):
    body = re.split(r"^\[(?!Desktop Entry\])", text, maxsplit=1, flags=re.M)[0]
    if re.search(r"^Type=(?!Application)", body, re.M) or re.search(r"^Hidden=true", body, re.M | re.I):
        return None
    m = re.search(r"^Exec=(.+)$", body, re.M)
    return m.group(1).strip() if m else None


def starter_name(path, text):
    m = re.search(r"^Name=(.+)$", text, re.M)
    return m.group(1).strip() if m else os.path.basename(path)


def broken_starters(state):
    for folder, id, title, text in (
            (CONFIG + "/autostart", "autostart", _("Start entries without a program"),
             _("They try to start a removed program at every login")),
            (APPS, "starters", _("Menu entries without a program"), _("The program behind them no longer exists"))):
        bad, names = [], []
        for p in ls(folder):
            t = safe.read(p) if p.endswith(".desktop") else ""
            cmd = starter_command(t)
            # Monterra's own ones belong to the first group
            if cmd and not os.path.basename(p).startswith("monterra-") and program_missing(cmd):
                bad.append(p)
                names.append(starter_name(p, t))
        yield Item(id, "apps", "starter", title, text + ": " + ", ".join(names[:4]) + (" …" if len(names) > 4 else ""), bad)


def old_spices():
    bad = [p for d in (SPICES, OLD_SPICES) for p in ls(d)
           if "@" in os.path.basename(p) and not UUID.fullmatch(os.path.basename(p)) and os.path.isdir(p)
           and not xlet_installed(os.path.basename(p))]
    yield Item("spices", "apps", "extension", _("Settings of removed applets, desklets and extensions"),
               _("Some keep notes or lists in their settings – have a look at the list first"), bad)


# ------------------------------------------------------------------ Flatpak
FLATPAK_ID = re.compile(r"[A-Za-z_][\w-]*(\.[\w-]+){2,}")
FLATPAK_REF = re.compile(r"runtime/[\w.-]+/[\w-]+/[\w.-]+")
FLATPAK_BROWSERS = re.compile(r"^(org\.mozilla\.|org\.chromium\.|com\.google\.Chrome|com\.brave\.|com\.vivaldi\.|com\.opera\.|"
                              r"com\.microsoft\.Edge|io\.gitlab\.librewolf|net\.waterfox|app\.zen_browser|io\.github\.ungoogled_software)")
FLATPAK_KEEP = re.compile(r"jetbrains|google\.androidstudio|rclone|duplicity|dejadup|borg|vorta|pika|kopia|restic|ollama|lmstudio|bottles|"
                          r"lutris|wine|boxes|evolution|onedrive|dropbox|nextcloud|insync|mega|syncthing|obsidian|joplin|zotero|"
                          r"darktable|digikam|calibre|kdenlive|shotwell", re.I)


def flatpak_places():
    """(system, user) folders – None if it is not certain which programs are installed"""
    places = (SYSTEM + "/var/lib/flatpak", DATA + "/flatpak")
    if ls("/etc/flatpak/installations.d"):
        return None                            # further places, maybe on another drive
    for p in places:
        for q in (p, p + "/app", p + "/runtime"):
            if os.path.lexists(q) and not os.path.isdir(q) or os.path.isdir(q) and not os.access(q, os.R_OK | os.X_OK):
                return None                    # moved to a drive that is not there right now
    if not shutil.which("flatpak") and not any(ls(p + "/app") for p in places):
        return None
    return places


def flatpak_running():
    """programs that run right now, from the files Flatpak writes for each of them"""
    out = set()
    for d in ls("/run/user/%d/.flatpak" % os.getuid()):
        m = re.search(r"^name=(.+)$", safe.read(d + "/info"), re.M)
        pid = safe.read(d + "/pid").strip()
        if m and (not pid or os.path.exists("/proc/" + pid)):
            out.add(m.group(1).strip())
    return out


def dead_links(folder):
    return [os.path.join(d, n) for d, dirs, files in os.walk(folder) for n in dirs + files
            if os.path.islink(os.path.join(d, n)) and not os.path.exists(os.path.join(d, n))]


def flatpaks():
    places = flatpak_places()
    if not places:
        return
    system, user = places
    running = flatpak_running()

    def gone(app):
        return FLATPAK_ID.fullmatch(app) and app not in running and not any(
            os.path.lexists(os.path.join(b, kind, app)) for b in places for kind in ("app", "runtime"))

    # folders of removed programs
    folders = [p for p in ls(HOME + "/.var/app") if os.path.isdir(p) and not os.path.islink(p)]
    for p in folders:
        app = os.path.basename(p)
        if gone(app):
            yield Item("flatpak:" + app, "flatpak", "package", _("Data of %s") % app,
                       _("Data of a removed Flatpak program – may contain your own files or logins"), [p], personal=True)
    # permissions
    yield Item("flatpak-permissions", "flatpak", "shield", _("Permissions of removed Flatpak programs"),
               _("Changed permissions that stayed behind"), [p for p in ls(user + "/overrides") if gone(os.path.basename(p))])
    # caches of installed ones
    others = []
    for p in folders:
        app = os.path.basename(p)
        if gone(app) or FLATPAK_KEEP.search(app):
            continue
        cache = ls(p + "/cache")
        if FLATPAK_BROWSERS.match(app):
            yield Item("flatpak-cache:" + app, "flatpak", "browser", _("%s cache") % app,
                       _("Stored copies of web pages. Logins, history and bookmarks stay."), cache, forever=True, ticked=True,
                       busy=_("%s is running – close it first") % app if app in running else None)
        elif app not in running:
            others += cache
    yield Item("flatpak-caches", "flatpak", "cache", _("Caches of other installed Flatpak programs"),
               _("Programs that are running right now are left out"), others, forever=True)
    yield Item("flatpak-links", "flatpak", "starter", _("Menu entries and icons of removed Flatpak programs"),
               _("Links that lead nowhere"), dead_links(user + "/exports"), forever=True, ticked=True)
    # runtimes nobody needs any more; Flatpak itself knows which
    for of_user, refs, space in unused_runtimes():
        text = _("No installed program needs them. Needed again, they are downloaded again.")
        if of_user:
            yield Item("flatpak-runtimes", "flatpak", "package", _("Unused Flatpak runtimes"), text, forever=True, size=space, details=refs,
                       edits=[Edit(_("Remove runtimes"), lambda refs=refs: remove_runtimes(refs))])
        else:
            yield Item("flatpak-runtimes-system", "flatpak", "package", _("Unused Flatpak runtimes (whole system)"), text, size=space,
                       details=refs, root=["flatpak uninstall --system --noninteractive --assumeyes " + shlex.quote(r) for r in refs])
    # the same for the whole system
    if not other_users():
        left = [p for p in ls(system + "/overrides") if gone(os.path.basename(p)) and os.path.isfile(p)]
        if left:
            yield Item("flatpak-permissions-system", "flatpak", "shield", _("Permissions of removed Flatpak programs (whole system)"),
                       _("Changed permissions that stayed behind"), details=left, size=safe.size(left),
                       root=["rm -f -- " + " ".join(map(shlex.quote, left))])
    links = dead_links(system + "/exports")
    if links:
        yield Item("flatpak-links-system", "flatpak", "starter", _("Menu entries of removed Flatpak programs (whole system)"),
                   _("Links that lead nowhere"), details=links, size=0, root=["find /var/lib/flatpak/exports -xtype l -delete"])
    parts = [p for p in glob.glob(SYSTEM + "/var/tmp/flatpak-cache-*") if os.path.isdir(p) and not os.path.islink(p) and age(p) > 2]
    if parts:
        yield Item("flatpak-downloads", "flatpak", "clock", _("Interrupted Flatpak downloads"), _("Older than two days"), details=parts,
                   size=safe.size(parts), root=["find /var/tmp -mindepth 1 -maxdepth 1 -type d -name 'flatpak-cache-*' -mtime +1 "
                                                "-exec rm -rf -- {} +"])


def unused_runtimes():
    """(own installation?, refs, space); pinned ones and those of the graphics card are left out by Flatpak"""
    try:
        import gi
        gi.require_version("Flatpak", "1.0")
        from gi.repository import Flatpak
    except (ImportError, ValueError):
        return                                 # not installed; Mint's software manager brings it along
    for of_user, folder in ((True, DATA + "/flatpak/repo"), (False, SYSTEM + "/var/lib/flatpak/repo")):
        if SYSTEM or not os.path.isdir(folder):
            continue
        try:
            place = Flatpak.Installation.new_user(None) if of_user else Flatpak.Installation.new_system(None)
            found = [r for r in place.list_unused_refs(None, None) if FLATPAK_REF.fullmatch(r.format_ref())]
        except (safe.GLib.Error, AttributeError) as e:
            safe.log("flatpak: %s" % e)
            continue
        if found:
            yield of_user, sorted(r.format_ref() for r in found), sum(r.get_installed_size() for r in found)


def remove_runtimes(refs):
    p = subprocess.run(["flatpak", "uninstall", "--user", "--noninteractive", "--assumeyes", *refs], stdin=subprocess.DEVNULL,
                       capture_output=True, text=True, check=False)
    if p.returncode:
        raise safe.Refused(p.stderr.strip()[-300:] or "flatpak")


# small programs whose settings hold nothing personal: name, commands, flatpak id, folders
CONFIGS = (
    ("VLC", ("vlc",), "org.videolan.VLC", (".config/vlc", ".local/share/vlc", ".cache/vlc")),
    ("mpv", ("mpv",), "io.mpv.Mpv", (".config/mpv", ".cache/mpv")),
    ("Celluloid", ("celluloid",), "io.github.celluloid_player.Celluloid", (".config/celluloid", ".cache/celluloid")),
    ("SMPlayer", ("smplayer",), "info.smplayer.SMPlayer", (".config/smplayer",)),
    ("Totem", ("totem",), "org.gnome.Totem", (".config/totem", ".local/share/totem", ".cache/totem")),
    ("Parole", ("parole",), "org.xfce.Parole", (".config/xfce4/parole", ".config/parole")),
    ("Audacious", ("audacious",), "org.atheme.audacious", (".config/audacious",)),
    ("Spotify", ("spotify",), "com.spotify.Client", (".config/spotify", ".cache/spotify")),
    ("Discord", ("discord",), "com.discordapp.Discord", (".config/discord",)),
    ("Skype", ("skypeforlinux",), "com.skype.Client", (".config/skypeforlinux",)),
    ("Zoom", ("zoom",), "us.zoom.Zoom", (".config/zoomus.conf", ".cache/zoom")),
    ("Steam Link", ("steamlink",), "com.valvesoftware.SteamLink", (".local/share/Valve Corporation/SteamLink",)),
    ("Terminator", ("terminator",), None, (".config/terminator",)),
    ("Tilix", ("tilix",), None, (".config/tilix",)),
    ("Geany", ("geany",), "org.geany.Geany", (".config/geany",)),
    ("Kate", ("kate", "kwrite"), "org.kde.kate", (".config/katerc", ".config/katevirc", ".config/kwriterc", ".local/share/kate")),
    ("Dolphin", ("dolphin",), "org.kde.dolphin", (".config/dolphinrc", ".local/share/dolphin")),
    ("Okular", ("okular",), "org.kde.okular", (".config/okularrc", ".config/okularpartrc")),
    ("Gwenview", ("gwenview",), "org.kde.gwenview", (".config/gwenviewrc", ".local/share/gwenview", ".cache/gwenview")),
    ("htop", ("htop",), None, (".config/htop",)),
    ("Neofetch", ("neofetch",), None, (".config/neofetch",)),
    ("BleachBit", ("bleachbit",), None, (".config/bleachbit", ".cache/bleachbit")),
    ("Plank", ("plank",), None, (".config/plank", ".cache/plank")),
    ("Conky", ("conky",), None, (".config/conky",)),
    ("Cairo-Dock", ("cairo-dock",), None, (".config/cairo-dock",)),
    ("Guake", ("guake",), None, (".config/guake",)),
    ("Variety", ("variety",), None, (".config/variety",)),
)


def old_configs(state):
    for name, commands, flatpak, folders in CONFIGS:
        paths = [os.path.join(HOME, f) for f in folders if os.path.lexists(os.path.join(HOME, f))]
        if not paths or any(not program_missing(c) or c in state.programs for c in commands):
            continue
        if flatpak and flatpak_installed(flatpak):
            continue
        # started from a file of its own (AppImage, unpacked folder)? then a starter usually knows it
        if any(re.search(r"^Exec=.*" + re.escape(c), t, re.M | re.I) for c in commands for t in state.starters.values()):
            continue
        if min(age(p) for p in paths) < 14:
            continue
        yield Item("config:" + name, "apps", "config", _("Settings of %s") % name, _("The program is not installed"), paths)


# ------------------------------------------------------------------ packages
PACKAGE = re.compile(r"[a-z0-9][a-z0-9+.-]*(:[a-z0-9]+)?")
KERNEL = re.compile(r"linux-(image|image-unsigned|headers|modules|modules-extra|tools|buildinfo|objects|signatures)-(\w+-)*\d")
# purging these may delete databases, mailboxes, machines or websites
SERVERS = re.compile(r"(postgres|mysql|mariadb|mongo|redis|influx|couch|elastic|slapd|docker|containerd|podman|lxc|lxd|incus|libvirt|"
                     r"qemu|virtualbox|snapd|flatpak|nextcloud|owncloud|gitlab|jenkins|apache|nginx|lighttpd|samba|nfs|dovecot|"
                     r"postfix|exim|mail|grafana|prometheus|plex|jellyfin|emby|home-?assistant|mosquitto|backup|timeshift|borg|"
                     r"cryptsetup|lvm|mdadm|zfs|btrfs|grub|shim|systemd|network-manager|sudo|polkit|pam|lightdm|cinnamon|mint)")
DANGER = re.compile(r"/var/(lib|www|mail|spool|backups)|/srv|/home|/root|/opt|deluser|userdel")


def residual_packages():
    try:
        out = subprocess.run(["dpkg-query", "-W", "-f=${db:Status-Abbrev}|${binary:Package}\n"], capture_output=True,
                             text=True, timeout=30, env=dict(os.environ, LC_ALL="C"), check=False).stdout
    except (OSError, subprocess.SubprocessError):
        return
    names = [n for s, _bar, n in (line.partition("|") for line in out.splitlines()) if s.startswith("rc") and PACKAGE.fullmatch(n)]
    running = os.uname().release
    kernels, rest = [], []
    for n in names:
        if KERNEL.match(n):
            if running not in n and re.sub(r"-[a-z]+$", "", running) not in n:
                kernels.append(n)
        elif not SERVERS.search(n) and not DANGER.search(purge_script(n)):
            rest.append(n)

    def command(name):
        # look once more directly before: only packages that are still removed
        q = shlex.quote(name)
        return "case \"$(dpkg-query -W -f='${db:Status-Abbrev}' %s 2>/dev/null)\" in rc*) dpkg --purge %s ;; esac" % (q, q)

    if kernels:
        yield Item("kernels", "system", "kernel", _("Settings of removed kernels"), _("The kernels themselves are already gone"),
                   root=map(command, kernels), details=kernels, size=0)
    if rest:
        yield Item("packages", "system", "package", _("Settings of removed packages"),
                   _("System settings that stayed behind. Packages that could take data along are left out."),
                   root=map(command, rest), details=rest, size=0)


def purge_script(name):
    base = SYSTEM + "/var/lib/dpkg/info/"
    return safe.read(base + name + ".postrm") or safe.read(base + name.split(":")[0] + ".postrm")


# ------------------------------------------------------------------ caches
BROWSERS = (("Firefox", ".cache/mozilla/firefox/*", ("firefox", "firefox-bin", "firefox-esr")),
            ("Chromium", ".cache/chromium", ("chromium", "chromium-browser")),
            ("Google Chrome", ".cache/google-chrome", ("chrome", "google-chrome")),
            ("Brave", ".cache/BraveSoftware", ("brave", "brave-browser")),
            ("Vivaldi", ".cache/vivaldi", ("vivaldi", "vivaldi-bin")),
            ("Opera", ".cache/opera", ("opera",)),
            ("Microsoft Edge", ".cache/microsoft-edge", ("msedge", "microsoft-edge")),
            ("LibreWolf", ".cache/librewolf", ("librewolf",)),
            ("Thunderbird", ".cache/thunderbird", ("thunderbird", "thunderbird-bin")))
# more than a cache: changes that are not uploaded yet, local history, large downloads, parts of running programs
KEEP_CACHE = re.compile(r"^(\.|mozilla$|thumbnails$|monterra|dconf|gvfs|ibus|fcitx|keyring|at-spi|jetbrains|google/androidstudio|google$|rclone|"
                        r"duplicity|deja-dup|borg|restic|kopia|vorta|huggingface|torch|whisper|ollama|lm-studio|gnome-boxes|wine|"
                        r"evolution|flatpak|sessions|xsession|cinnamon|nemo|obexd|tracker|bazel|ccache|sccache|onedrive|dropbox|nextcloud|"
                        r"insync|megasync|syncthing|obsidian|joplin|zotero|darktable|digikam|calibre|kdenlive|shotwell|geeqie)", re.I)


def newest(path, limit):
    """Is anything below used after limit? (stops at the first hit)"""
    todo = [path]
    while todo:
        p = todo.pop()
        try:
            st = os.lstat(p)
            if max(st.st_mtime, st.st_atime if not os.path.isdir(p) else 0) > limit:
                return True
            if os.path.isdir(p) and not os.path.islink(p):
                todo += [e.path for e in os.scandir(p)]
        except OSError:
            return True                        # unreadable: leave it
    return False


def caches(state):
    for name, where, programs in BROWSERS:
        paths = glob.glob(os.path.join(HOME, where))
        busy = _("%s is running – close it first") % name if state.programs & set(programs) else None
        yield Item("cache:" + name, "cache", "browser", _("%s cache") % name, _("Stored copies of web pages. Logins, history and bookmarks stay.")
                   if name != "Thunderbird" else _("Stored copies. Mails and accounts stay."), paths, forever=True, ticked=True, busy=busy)
    yield Item("thumbnails", "cache", "image", _("Preview pictures"), _("The file manager draws them again when needed"),
               ls(CACHE + "/thumbnails"), forever=True, ticked=True)
    yield Item("session-log", "cache", "log", _("Old session log"), _("Messages from the previous session"),
               [HOME + "/.xsession-errors.old"], forever=True, ticked=True)
    known = {w.split("/")[1] for _n, w, _p in BROWSERS}
    limit = time.time() - 90 * DAY
    old = [p for p in ls(CACHE) if os.path.basename(p) not in known and not KEEP_CACHE.match(os.path.basename(p))
           and safe.allowed(p) and not newest(p, limit)]
    yield Item("old-caches", "cache", "clock", _("Caches unused for 90 days"),
               _("Temporary files of programs you have not used for a long time"), old, forever=True)
    trash = ls(DATA + "/Trash/files") + ls(DATA + "/Trash/info")
    n = len(ls(DATA + "/Trash/files"))
    yield Item("trash", "cache", "trash", _("Trash"), (_("1 item – cannot be restored afterwards") if n == 1
               else _("%d items – cannot be restored afterwards") % n), trash, forever=True)


# ------------------------------------------------------------------ system (one password for everything)
def system_files():
    debs = glob.glob(SYSTEM + "/var/cache/apt/archives/*.deb")
    if debs:
        yield Item("apt", "system", "package", _("Downloaded installation packages"),
                   _("Already installed; needed again they are downloaded again"), root=["apt-get clean"],
                   details=[os.path.basename(d) for d in debs], size=safe.size(debs))
    old = [p for p in glob.glob(SYSTEM + "/var/log/journal/*/*@*.journal*") if age(p) > 14]
    if old and shutil.which("journalctl"):
        yield Item("journal", "system", "log", _("System log older than 14 days"), _("The last two weeks stay for troubleshooting"),
                   root=["journalctl --quiet --vacuum-time=14d"], details=[os.path.basename(p) for p in old], size=safe.size(old))
    crash = [p for p in ls(SYSTEM + "/var/crash") if p.endswith((".crash", ".upload", ".uploaded")) and age(p) > 7]
    if crash:
        yield Item("crash", "system", "warning", _("Crash reports older than 7 days"), _("Written when a program crashed"),
                   root=["find /var/crash -mindepth 1 -maxdepth 1 -type f \\( -name '*.crash' -o -name '*.upload' -o -name '*.uploaded' \\) "
                         "-mtime +6 -delete"], details=[os.path.basename(p) for p in crash], size=safe.size(crash))


def scan(problem=None):
    """All leftovers. A part that fails is left out and reported, the others still work."""
    state, out = State(), []
    for part in (lambda: monterra_programs(state), lambda: monterra_xlets(state), lambda: monterra_theme(state),
                 lambda: monterra_system(state), lambda: broken_starters(state), old_spices, flatpaks,
                 lambda: old_configs(state), lambda: caches(state), system_files, residual_packages):
        try:
            out += [i for i in part() if i]
        except Exception as e:                 # noqa: BLE001
            safe.log("search failed: %r" % e)
            if problem:
                problem(e)
    return out
