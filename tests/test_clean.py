#!/usr/bin/python3
"""Monterra Cleaner – tests in an artificial home folder. Must not run as root, touches nothing real.
   python3 tests/test_clean.py            (in a dbus-run-session, so that no real settings are used)"""
import os, shutil, subprocess, sys, tempfile, time, unittest

HOME = tempfile.mkdtemp(prefix="cleaner-test-", dir=os.path.expanduser("~"))
os.environ.update(HOME=HOME, LANGUAGE="en", LC_ALL="C.UTF-8", GSETTINGS_BACKEND="memory", XDG_DATA_HOME=HOME + "/.local/share",
                  XDG_CONFIG_HOME=HOME + "/.config", XDG_CACHE_HOME=HOME + "/.cache")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
from monterra_cleaner import clean, safe, scan  # noqa: E402

LONG_AGO = time.time() - 200 * 86400


def put(rel, text="x", old=False, base=HOME):
    p = os.path.join(base, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w") as f:
        f.write(text)
    if old:
        os.utime(p, (LONG_AGO, LONG_AGO))
    return p


def tree():
    out = set()
    for d, dirs, files in os.walk(HOME):
        out |= {os.path.relpath(os.path.join(d, n), HOME) for n in files + dirs}
    return {p for p in out if not p.startswith((".local/share/Trash", ".local/share/monterra-cleaner-log"))}


class Base(unittest.TestCase):
    def setUp(self):
        for n in os.listdir(HOME):
            p = os.path.join(HOME, n)
            for tries in range(20):              # GVfs may still be writing its notes about the trash
                try:
                    shutil.rmtree(p) if os.path.isdir(p) and not os.path.islink(p) else os.unlink(p)
                    break
                except OSError:
                    if tries == 19:
                        raise
                    time.sleep(0.05)
        self.sys = tempfile.mkdtemp(prefix="cleaner-sys-", dir=os.path.dirname(HOME))
        scan.SYSTEM = self.sys
        self.lists = {}
        safe.get_list = lambda k: list(self.lists.get(k, []))
        safe.set_list = lambda k, v: self.lists.__setitem__(k, v)
        self.real_procs = scan.processes
        scan.processes = lambda: []
        # no packages of the real system
        self.dpkg("")
        self.path = os.environ["PATH"]
        os.environ["PATH"] = self.sys + "/bin:" + self.path

    def dpkg(self, text):
        os.chmod(put("bin/dpkg-query", "#!/bin/sh\ncat <<X\n%s\nX\n" % text, base=self.sys), 0o755)

    def tearDown(self):
        os.environ["PATH"] = self.path
        shutil.rmtree(self.sys)
        scan.processes = self.real_procs

    def items(self):
        bad = []
        r = {i.id: i for i in scan.scan(bad.append)}
        self.assertEqual(bad, [])
        return r

    def go(self, *ids):
        have = self.items()
        chosen = [have[i] for i in ids] if ids else [i for i in have.values() if i.ticked]
        return clean.clean(chosen)

    def trash(self):
        t = HOME + "/.local/share/Trash/files"
        return set(os.listdir(t)) if os.path.isdir(t) else set()


class Guard(Base):
    def test_refused(self):
        link = HOME + "/.config/linked"
        os.makedirs(HOME + "/Documents/a")
        os.makedirs(HOME + "/.config")
        os.symlink(HOME + "/Documents", link)
        for p in ("/", "/etc/passwd", HOME, HOME + "/", HOME + "/Documents", HOME + "/Documents/a", HOME + "/.config", HOME + "/.cache",
                  HOME + "/.local", HOME + "/.local/share", HOME + "/.config/", HOME + "/.config/../Documents/a", HOME + "/.config/x/..",
                  HOME + "/.config/cinnamon", HOME + "/.config/cinnamon/spices", HOME + "/.config/dconf/user", HOME + "/.ssh/id",
                  HOME + "/.local/share/keyrings/login.keyring", HOME + "/.local/share/applications", HOME + "/.config/autostart",
                  HOME + "/.local/share/icons", HOME + "/.local/share/icons/hicolor", HOME + "/.mozilla/firefox", HOME + "/.bashrc",
                  link + "/a", HOME + "x/.config/y", "relative", "", HOME + "/.config//x", HOME + "/.cache/mozilla"):
            with self.assertRaises(safe.Refused, msg=p):
                safe.remove(p, True)
        self.assertTrue(os.path.isdir(HOME + "/Documents/a"))

    def test_link_itself(self):
        doc = put("Documents/a.txt")
        os.makedirs(HOME + "/.cache/thing")
        os.symlink(HOME + "/Documents", HOME + "/.cache/thing/link")
        os.symlink(HOME + "/Documents", HOME + "/.cache/link")
        safe.remove(HOME + "/.cache/link", True)
        safe.remove(HOME + "/.cache/thing", True)
        self.assertTrue(os.path.exists(doc))
        self.assertFalse(os.path.lexists(HOME + "/.cache/thing"))

    def test_mounted(self):
        put(".cache/thing/drive/file")
        real, safe.mounts = safe.mounts, lambda: {"/", HOME + "/.cache/thing/drive"}
        try:
            with self.assertRaises(safe.Refused):
                safe.remove(HOME + "/.cache/thing", True)
        finally:
            safe.mounts = real

    def test_read_only_folder(self):
        put(".cache/thing/a/b")
        os.chmod(HOME + "/.cache/thing/a", 0o500)
        safe.remove(HOME + "/.cache/thing", True)
        self.assertFalse(os.path.exists(HOME + "/.cache/thing"))

    def test_hard_links_once(self):
        a = put(".cache/x/a", "y" * 100000)
        one = safe.size([HOME + "/.cache/x"])
        os.link(a, HOME + "/.cache/x/b")
        self.assertEqual(safe.size([HOME + "/.cache/x"]), one)


class Monterra(Base):
    def files_leftovers(self):
        for p in (".config/monterra-files/settings.json", ".cache/monterra-files/log.txt", ".local/bin/monterra-files",
                  ".local/share/applications/monterra-files.desktop", ".local/share/icons/hicolor/scalable/apps/monterra-files.svg"):
            put(p)
        put(".local/share/dbus-1/services/org.freedesktop.FileManager1.service", "Exec=/x/monterra-files.py")
        put(".config/mimeapps.list", "[Default Applications]\n# comment\ninode/directory=monterra-files.desktop;\ntext/plain=xed.desktop;\n\n"
            "[Added Associations]\ninode/directory=nemo.desktop;monterra-files.desktop;\n")
        self.lists = {"enabled-extensions": ["a@b", "monterra-files-blur@monterra"], "favorite-apps": ["x.desktop", "monterra-files.desktop"]}

    def test_files_removed(self):
        self.files_leftovers()
        r = self.go()
        self.assertEqual(r.errors, [])
        self.assertFalse([p for p in tree() if "monterra" in p], tree())
        self.assertIn("text/plain=xed.desktop;", safe.read(HOME + "/.config/mimeapps.list"))
        self.assertEqual(safe.read(HOME + "/.config/mimeapps.list").count("monterra"), 0)
        self.assertIn("inode/directory=nemo.desktop;\n", safe.read(HOME + "/.config/mimeapps.list"))
        self.assertEqual(self.lists, {"enabled-extensions": ["a@b"], "favorite-apps": ["x.desktop", "nemo.desktop"]})
        self.assertIn("monterra-files.desktop", self.trash())           # can be restored
        copies = subprocess.run(["grep", "-rl", "monterra-files.desktop", safe.OWN + "/copies"], capture_output=True, text=True).stdout
        self.assertIn("mimeapps.list", copies)
        self.assertEqual(list(self.items()), ["trash"])

    def test_files_installed(self):
        self.files_leftovers()
        put(".local/share/monterra-files/monterra-files.py")
        self.assertEqual(self.items(), {})

    def test_files_running_without_install(self):
        self.files_leftovers()
        scan.processes = lambda: [["/usr/bin/python3", "/tmp/Monterra-Files/monterra-files.py"]]
        self.assertEqual(self.items(), {})

    def test_foreign_service_stays(self):
        self.files_leftovers()
        s = put(".local/share/dbus-1/services/org.freedesktop.FileManager1.service", "Exec=/usr/bin/other")
        self.go()
        self.assertTrue(os.path.exists(s))

    def test_installed_between_search_and_click(self):
        self.files_leftovers()
        chosen = list(self.items().values())
        put(".local/share/monterra-files/monterra-files.py")
        before = tree()
        clean.clean(chosen)
        self.assertEqual(tree(), before)

    def test_new_files_after_search_stay(self):
        self.files_leftovers()
        chosen = [i for i in self.items().values()]
        extra = put(".local/share/monterra-files/something")
        clean.clean(chosen)
        self.assertTrue(os.path.exists(extra))

    def test_widget(self):
        u = "monterra-todo@monterra"
        put(".config/cinnamon/spices/%s/1.json" % u)
        put(".local/share/locale/de/LC_MESSAGES/%s.mo" % u)
        put(".local/share/locale/de/LC_MESSAGES/%s.1.3.1.mo" % u)
        put(".local/share/locale/de/LC_MESSAGES/other.mo")
        own = put(".local/share/monterra-todo/list-1.json", "my list")
        self.lists = {"enabled-desklets": ["clock@cinnamon.org:1:0:0", u + ":5:10:10"]}
        i = self.items()
        self.assertEqual((i[u].ticked, i[u + ":own"].ticked, i[u + ":own"].personal), (True, False, True))
        self.go()
        self.assertTrue(os.path.exists(own))
        self.assertTrue(os.path.exists(HOME + "/.local/share/locale/de/LC_MESSAGES/other.mo"))
        self.assertFalse([p for p in tree() if u in p])
        self.assertEqual(self.lists["enabled-desklets"], ["clock@cinnamon.org:1:0:0"])
        self.go(u + ":own")
        self.assertIn("monterra-todo", self.trash())

    def test_widget_installed(self):
        u = "monterra-todo@monterra"
        put(".config/cinnamon/spices/%s/1.json" % u)
        put(".local/share/cinnamon/desklets/%s/metadata.json" % u)
        put(".local/share/monterra-todo/list-1.json")
        put(".local/share/monterra-todo/list-2-removed-2026-11-27.json", old=True)
        put(".local/share/monterra-todo/list-3-removed-2026-12-24.json")
        i = self.items()
        self.assertEqual(list(i), [u + ":old"])
        self.assertEqual([os.path.basename(p) for p in i[u + ":old"].paths], ["list-2-removed-2026-11-27.json"])
        self.assertFalse(i[u + ":old"].ticked)

    def test_half_deleted_and_unknown_extension(self):
        put(".local/share/cinnamon/extensions/monterra-lock-screen@monterra/extension.js")            # metadata.json is gone
        put(".config/cinnamon/spices/monterra-something-new@monterra/1.json")
        i = self.items()
        self.assertEqual({k: v.title for k, v in i.items()}, {"monterra-lock-screen@monterra": "Monterra Lock Screen",
                                                              "monterra-something-new@monterra": "Monterra Something New"})
        self.go()
        self.assertFalse([p for p in tree() if "@monterra" in p])

    def test_retired_extensions(self):
        olds = ["monterra-fenster@monterra", "monterra-fenstergroesse@monterra", "monterra-window-shadows@monterra",
                "monterra-window-size@monterra"]
        for u in olds:
            put(".local/share/cinnamon/extensions/%s/metadata.json" % u)
        put(".themes/Monterra/index.theme")
        put(".config/monterra/fenstergroessen.json")
        # up to Monterra 1.7.3 only the former names are left over, the others are in use
        self.assertEqual(sorted(self.items()), olds[:2])
        shutil.rmtree(HOME + "/.themes")
        self.assertNotIn(HOME + "/.config/monterra", [p for i in self.items().values() for p in i.paths])
        put(".themes/Monterra/index.theme")
        put(".local/share/cinnamon/extensions/monterra-lock-screen@monterra/metadata.json")
        self.assertEqual(sorted(self.items()), olds)                 # 1.8 dropped them
        self.go()
        self.assertTrue(scan.xlet_installed("monterra-lock-screen@monterra") and not any(map(scan.xlet_installed, olds)))
        self.assertNotIn(".config/monterra/fenstergroessen.json", tree())

    def test_recorder(self):
        n = "monterra-analog-audio-recorder"
        for p in (".config/%s/settings.json", ".config/%s/cover", ".cache/%s/covers/a.2.json", ".local/bin/%s",
                  ".local/share/applications/%s.desktop", ".local/share/icons/hicolor/scalable/apps/%s.svg"):
            put(p % n)
        put(".config/monterra-analog/settings.json")
        music = put("Music/Monterra Analog Audio Recorder/a.wav")
        self.lists = {"favorite-apps": [n + ".desktop", "x.desktop"]}
        self.assertEqual(sorted(self.items()), ["monterra-analog", n])
        put(".local/share/%s/%s.py" % (n, n))
        self.assertEqual(list(self.items()), ["monterra-analog"])
        os.unlink(HOME + "/.local/share/%s/%s.py" % (n, n))
        self.go()
        self.assertTrue(os.path.exists(music))
        self.assertFalse([p for p in tree() if "monterra-analog" in p])
        self.assertEqual(self.lists["favorite-apps"], ["x.desktop"])

    def test_avision_center(self):
        n = "monterra-avision-center"
        for p in (".cache/%s/thumbs/a.jpg", ".cache/%s/log.txt", ".local/bin/%s", ".local/share/%s.new/x",
                  ".config/autostart/%s.desktop",
                  ".local/share/applications/%s.desktop", ".local/share/icons/hicolor/scalable/apps/%s.svg"):
            put(p % n)
        for f in ("settings.json", "playlists.json", "profiles/a.mmprofile", "web/cookies.sqlite"):
            put(".config/%s/%s" % (n, f))
        main = put(".local/share/%s/%s.py" % (n, n))
        mimes = put(".config/mimeapps.list", "[Default Applications]\nvideo/mp4=%s.desktop;xplayer.desktop;\n" % n)
        mine = [put("Videos/a.mp4"), put("Music/a.mp3"), put("Pictures/a.jpg"), put("Documents/a.mmprofile")]
        self.lists = {"favorite-apps": [n + ".desktop", "x.desktop"]}
        self.assertEqual(self.items(), {})                           # installed
        os.unlink(main)
        scan.processes = lambda: [["/usr/bin/python3", "/tmp/unpacked/monterra-avision-center.py"]]
        self.assertEqual(self.items(), {})                           # running from its unpacked folder
        scan.processes = lambda: []
        i = self.items()
        self.assertEqual({k: v.ticked for k, v in i.items()}, {n: True, n + ":own": False})
        self.assertTrue(i[n + ":own"].personal)
        self.assertEqual(i[n + ":own"].edits, [])                    # never signed in: the keyring is left alone
        self.assertEqual(self.go().errors, [])
        self.assertEqual(list(k for k in self.items() if k != "trash"), [n + ":own"])
        self.assertTrue(os.path.isfile(HOME + "/.config/%s/profiles/a.mmprofile" % n))
        self.assertEqual(safe.read(mimes), "[Default Applications]\nvideo/mp4=xplayer.desktop;\n")
        self.assertEqual(self.lists["favorite-apps"], ["x.desktop"])
        for text, there in (('{"client": {"id": "x"}}', False),       # imported with a profile, never signed in
                            ('{"signed": true, "refresh": "k"}', False), ('{"signed": false}', False),
                            ("[]", True), ("{broken", True), ('{"client": {"id": "x"}, "signed": true}', True)):
            put(".config/%s/youtube.json" % n, text)
            self.assertEqual(bool(self.items()[n + ":own"].edits), there, text)
        put(".config/%s/lists/a.m3u" % n)
        put(".config/%s/logos/a.png" % n)
        real, asked = scan.forget_youtube, []
        scan.forget_youtube = lambda: asked.append(1)
        try:
            self.assertEqual(self.go(n + ":own").errors, [])
        finally:
            scan.forget_youtube = real
        self.assertEqual(asked, [1])
        self.assertFalse([p for p in tree() if n in p and "Trash" not in p and "cleaner-log" not in p])
        self.assertTrue(all(map(os.path.exists, mine)))

    def test_avision_unpacked(self):
        n = "monterra-avision-center"
        app = put("Downloads/x/%s.py" % n)
        start = put(".config/autostart/%s.desktop" % n, '[Desktop Entry]\nType=Application\nExec="/usr/bin/python3" "%s" "--autostart"\n' % app)
        self.assertEqual(self.items(), {})                           # still starts the copy in that folder
        os.unlink(app)
        self.assertEqual(self.items()[n].paths, [start])
        starter = put(".local/bin/" + n)                             # as the installer has it: the starter is left, the program is not
        put(".config/autostart/%s.desktop" % n, '[Desktop Entry]\nType=Application\nExec="%s" "--autostart"\nTryExec=%s\n' % (starter, starter))
        self.assertEqual(set(self.items()[n].paths), {start, starter})
        put(".local/share/%s/%s.py" % (n, n))
        self.assertEqual(self.items(), {})

    def test_former_multivision(self):
        new, old = "monterra-avision-center", "monterra-multivision"
        signed = '{"client": {"id": "x"}, "signed": true}'
        main = put(".local/share/%s/%s.py" % (old, old))
        put(".config/%s/youtube.json" % old, signed)
        put(".cache/%s/log.txt" % old)
        put(".local/bin/" + old)
        self.assertEqual(self.items(), {})                           # 1.8 is still installed
        os.unlink(main)
        i = self.items()                                             # both programs are gone
        self.assertEqual({k: v.ticked for k, v in i.items()}, {old: True, old + ":own": False})
        self.assertEqual(len(i[old + ":own"].edits), 1)
        put(".local/share/%s/%s.py" % (new, new))                    # updated, not started yet: all this will be taken over
        self.lists = {"favorite-apps": ["a.desktop", old + ".desktop"]}
        i = self.items()
        self.assertEqual(list(i), [old])
        self.assertFalse([p for p in i[old].paths if "/.config/" in p or "/.cache/" in p])
        self.go()
        self.assertEqual(self.lists["favorite-apps"], ["a.desktop", new + ".desktop"])
        self.assertTrue(os.path.exists(HOME + "/.config/%s/youtube.json" % old) and os.path.exists(HOME + "/.cache/%s/log.txt" % old))
        put(".config/%s/youtube.json" % new, signed)                 # started: what is left is an old copy
        i = self.items()
        self.assertEqual({k: v.ticked for k, v in i.items() if k != "trash"}, {old: True, old + ":own": False})
        self.assertEqual(i[old + ":own"].edits, [])                  # the keyring belongs to the new program
        shutil.rmtree(HOME + "/.local/share/" + new)
        i = self.items()
        self.assertEqual([len(i[n + ":own"].edits) for n in (new, old)], [1, 0])
        put(".local/share/%s/%s.py" % (old, old))                    # the former program again: its sign-in stays
        i = self.items()
        self.assertNotIn(old + ":own", i)
        self.assertEqual(i[new + ":own"].edits, [])

    def test_unknown_program(self):
        put(".local/share/applications/monterra-new.desktop", "[Desktop Entry]\nName=Monterra New\nExec=\"%s/.local/bin/monterra-new\"\n" % HOME)
        put(".local/bin/monterra-new", "#!/bin/sh\nexec /usr/bin/python3 \"%s/.local/share/monterra-new/monterra-new.py\"\n" % HOME)
        put(".config/monterra-new/settings.json")
        put(".config/monterra-other/settings.json")                  # no starter: not certain, not shown
        put(".local/bin/monterra-tool", "#!/bin/sh\necho my own\n")
        self.assertEqual({k: v.title for k, v in self.items().items()}, {"monterra-new": "Monterra New"})
        put(".local/share/monterra-new/monterra-new.py")
        self.assertEqual(self.items(), {})
        shutil.rmtree(HOME + "/.local/share/monterra-new")
        self.go()
        self.assertEqual({p for p in tree() if "monterra-" in p and "/" in p}, {".config/monterra-other", ".config/monterra-other/settings.json",
                                                                                 ".local/bin/monterra-tool"})

    def test_seasons(self):
        u, w = "monterra-seasons@monterra", "Pictures/Monterra Seasons/"
        real, safe.GLib.get_user_special_dir = safe.GLib.get_user_special_dir, lambda _d: HOME + "/Pictures"
        try:
            for s in ("Spring", "Summer", "Autumn", "Winter"):
                for v in ("Light", "Dark"):
                    put(w + "Monterra-%s-%s.jpg" % (s, v))
            lst = put(".config/cinnamon/backgrounds/user-folders.lst", HOME + "/Pictures\n" + HOME + "/Pictures/Monterra Seasons\n")
            put(".config/cinnamon/spices/%s/1.json" % u)
            put(".local/share/locale/de/LC_MESSAGES/%s.mo" % u)
            meta = put(".local/share/cinnamon/extensions/%s/metadata.json" % u)
            self.assertEqual(self.items(), {})                       # installed
            os.unlink(meta)
            i = self.items()
            self.assertEqual({k: v.ticked for k, v in i.items()}, {u: True, "monterra-seasons:pictures": False})
            put(".config/cinnamon/state", "file://%s/Pictures/Monterra%%20Seasons/Monterra-Winter-Dark.jpg" % HOME)
            self.assertNotIn("monterra-seasons:pictures", self.items())             # still the wallpaper
            os.unlink(HOME + "/.config/cinnamon/state")
            mine = put(w + "my own.jpg")
            for p in (HOME + "/Pictures", HOME + "/Pictures/Monterra Seasons", mine, HOME + "/Pictures/a.jpg"):
                self.assertFalse(safe.allowed(p), p)
            self.assertEqual(len(self.items()["monterra-seasons:pictures"].paths), 8)
            os.unlink(mine)
            self.assertEqual(self.go(u, "monterra-seasons:pictures").errors, [])
            self.assertIn("Monterra Seasons", self.trash())
            self.assertEqual(sorted(k for k in self.items() if k != "trash"), ["monterra-seasons:list"])
            self.go("monterra-seasons:list")
            self.assertEqual(safe.read(lst), HOME + "/Pictures\n")
        finally:
            safe.GLib.get_user_special_dir = real

    def test_wallpaper_pack(self):
        """version 1.1: assistant in its own folder, menu entry, icon, extension that may be switched off"""
        u = "monterra-seasons@monterra"
        app = put(".local/share/monterra-seasons/installer.py")
        put(".local/share/monterra-seasons/login/a.jpg")
        put(".local/share/applications/monterra-seasons.desktop", '[Desktop Entry]\nName=Pack\nExec=/usr/bin/python3 "%s"\n' % app)
        put(".local/share/icons/hicolor/scalable/apps/monterra-seasons.svg")
        put(".config/cinnamon/spices/%s/%s.json" % (u, u))
        self.lists = {"favorite-apps": ["monterra-seasons.desktop", "firefox.desktop"]}
        self.assertEqual(self.items(), {})                           # installed, motion and lock screen off
        os.unlink(app)
        i = self.items()
        self.assertEqual({k: v.ticked for k, v in i.items()}, {"monterra-seasons": True, u: True})
        self.assertEqual(self.go().errors, [])
        self.assertEqual({p for p in tree() if "monterra" in p}, set())
        self.assertEqual(self.lists["favorite-apps"], ["firefox.desktop"])

    def test_wallpaper_pack_login(self):
        k, pic = "monterra-seasons:login", "/usr/share/backgrounds/Monterra-Seasons/Monterra-Winter-Dark.jpg"
        conf, note = self.sys + "/etc/lightdm/slick-greeter.conf", self.sys + "/etc/lightdm/slick-greeter.monterra-seasons.json"
        real, clean.ROOT = clean.ROOT, ["/bin/sh", "-c"]
        ours = "# mine\n[Greeter]\nbackground=%s\nbackground-color=#112233\ndraw-user-backgrounds=false\ntheme-name=Mint-Y\n" % pic

        def lay(old, text=ours):
            put(pic[1:], base=self.sys)
            put("etc/lightdm/slick-greeter.conf", text, base=self.sys)
            put("etc/lightdm/slick-greeter.monterra-seasons.json", old, base=self.sys)
        try:
            lay('{"file": true, "values": {"background": "/a b.jpg", "background-color": null, "draw-user-backgrounds": "true"}}')
            app = put(".local/share/monterra-seasons/installer.py")
            self.assertEqual(self.items(), {})                       # installed
            os.unlink(app)
            self.assertFalse(self.items()[k].ticked)                 # still to be seen
            r = self.go(k)
            self.assertEqual((r.errors, r.done), ([], [k]))
            self.assertEqual(safe.read(conf), "# mine\n[Greeter]\nbackground=/a b.jpg\ndraw-user-backgrounds=true\ntheme-name=Mint-Y\n")
            self.assertFalse(os.path.exists(note) or os.path.exists(self.sys + os.path.dirname(pic)))
            self.assertNotIn(k, self.items())
            lay('{"file": false, "values": {}}', "[Greeter]\nbackground=%s\n" % pic)      # there was no file before
            self.assertEqual(self.go(k).errors, [])
            self.assertFalse(os.path.exists(conf))
            lay("broken")                                            # note damaged: standard of Linux Mint
            self.assertEqual(self.go(k).errors, [])
            self.assertEqual(safe.read(conf), "# mine\n[Greeter]\ntheme-name=Mint-Y\n")
            lay("{}", "[Greeter]\nbackground=/other.jpg\n")          # something else is set by now
            self.assertTrue(self.items()[k].ticked)
            self.assertEqual(self.go(k).errors, [])
            self.assertEqual(safe.read(conf), "[Greeter]\nbackground=/other.jpg\n")
        finally:
            clean.ROOT = real

    def test_applet_entry(self):
        self.lists = {"enabled-applets": ["panel1:left:0:monterra-menubar@monterra:12", "panel1:right:1:calendar@cinnamon.org:13"]}
        self.go()
        self.assertEqual(self.lists["enabled-applets"], ["panel1:right:1:calendar@cinnamon.org:13"])

    def theme_leftovers(self):
        put(".themes/Monterra-Green/index.theme")
        put(".themes/Mint-Y/index.theme")
        for p in ("monterra-paket.conf", "monterra-akzent.conf", "autostart/monterra-automatik.desktop", "systemd/user/monterra-automatik.path"):
            put(".config/" + p)
        put(".config/monterra-backup.dconf")
        put(".local/share/flatpak/overrides/global", "[Context]\nfilesystems=~/.themes:ro;xdg-music;~/.icons:ro;xdg-config/gtk-4.0:ro;"
            "xdg-config/gtk-3.0:ro;\nsockets=wayland;\n")
        put(".config/gtk-4.0/gtk.css", "a { color: red; }\n\n/* monterra-gtk4 – Anfang (von Monterra verwaltet) */\nb {}\n/* monterra-gtk4 – Ende */\n")
        put(".local/bin/cinnamon-settings", "# Monterra – Starter für Cinnamons Systemeinstellungen")
        put(".local/share/monterra/automatik/x.py")
        put(".icons/Monterra-Local/eigene-symbole.txt", "monterra-eigen-gimp\n")
        put(".local/share/applications/gimp.desktop", "[Desktop Entry]\nExec=sh\nIcon=monterra-eigen-gimp\n")
        put(".icons/Monterra-Local/eigene-eintraege.txt", HOME + "/.local/share/applications/gimp.desktop\tgimp\n/etc/passwd\troot\n")

    def test_theme_removed(self):
        self.theme_leftovers()
        i = self.items()
        self.assertFalse(i["monterra-theme:own"].ticked or i["monterra-theme:backup"].ticked)
        r = self.go()
        self.assertEqual(r.errors, [])
        left = {p for p in tree() if "onterra" in p}
        self.assertEqual({p for p in left if not p.startswith(".icons/Monterra-Local")}, {".config/monterra-backup.dconf"})
        self.assertEqual(safe.read(HOME + "/.config/gtk-4.0/gtk.css"), "a { color: red; }\n")
        self.assertIn(".themes/Mint-Y", tree())
        self.assertEqual(safe.read(HOME + "/.local/share/flatpak/overrides/global"), "[Context]\nfilesystems=xdg-music;\nsockets=wayland;\n")
        self.assertNotIn(".local/bin/cinnamon-settings", tree())
        self.go("monterra-theme:own")
        self.assertIn("Icon=gimp\n", safe.read(HOME + "/.local/share/applications/gimp.desktop"))

    def test_flatpak_rights(self):
        f = scan.without_flatpak_rights
        self.assertEqual(f("[Context]\nfilesystems=!xdg-config/gtk-3.0;!xdg-config/gtk-4.0;!~/.themes;!~/.icons;\n"), "[Context]\n")
        for own in ("filesystems=~/.themes:ro;\n", "filesystems=!~/.themes;!~/.icons;\n", "filesystems=home;\n"):
            self.assertEqual(f(own), own)

    def test_theme_without_own_symbols(self):
        self.theme_leftovers()
        os.unlink(HOME + "/.icons/Monterra-Local/eigene-symbole.txt")
        self.assertNotIn("monterra-theme:own", self.items())
        self.go()
        self.assertNotIn(".icons/Monterra-Local", tree())

    def test_theme_installed(self):
        self.theme_leftovers()
        put(".themes/Monterra/index.theme")
        self.assertEqual(self.items(), {})

    def test_foreign_settings_starter_stays(self):
        self.theme_leftovers()
        put(".local/bin/cinnamon-settings", "#!/bin/sh\nmy own")
        self.go()
        self.assertIn(".local/bin/cinnamon-settings", tree())

    def test_web_app_symbols_in_use_stay(self):
        self.theme_leftovers()
        put(".local/share/icons/hicolor/256x256/apps/monterra-webapp-nas.png")
        put(".local/share/monterra-webapps/backup/WebApp-NAS1.desktop")
        put(".local/share/applications/WebApp-NAS1.desktop", "[Desktop Entry]\nExec=sh\nIcon=monterra-webapp-nas\n")
        self.go()
        self.assertIn(".local/share/monterra-webapps/backup/WebApp-NAS1.desktop", tree())
        self.assertIn(".local/share/icons/hicolor/256x256/apps/monterra-webapp-nas.png", tree())

    def test_system_files(self):
        for p in ("usr/share/backgrounds/Monterra/a.jpg", "usr/share/themes/Monterra-Dark/x", "usr/share/plymouth/themes/monterra/monterra.plymouth"):
            put(p, base=self.sys)
        self.assertEqual(len(self.items()["monterra-system"].details), 3)
        put("etc/passwd", "eva:x:1005:1005::/home/eva:/bin/bash\n", base=self.sys)           # somebody else might use them
        self.assertNotIn("monterra-system", self.items())
        os.unlink(self.sys + "/etc/passwd")
        os.symlink(self.sys + "/usr/share/plymouth/themes/monterra/monterra.plymouth", self.sys + "/usr/share/plymouth/themes/default.plymouth")
        self.assertEqual(len(self.items()["monterra-system"].details), 2)                    # active start screen stays
        put("etc/lightdm/slick-greeter.conf", "theme-name=Monterra-Dark", base=self.sys)
        self.assertNotIn("monterra-system", self.items())

    def test_cleaner_itself_and_unknown_programs_stay(self):
        put(".local/share/monterra-cleaner/monterra-cleaner.py")
        put(".config/monterra-newthing/settings.json")
        self.assertEqual(self.items(), {})


class Programs(Base):
    def test_starters(self):
        a = ".config/autostart/"
        put(a + "gone.desktop", "[Desktop Entry]\nName=Gone\nExec=/usr/bin/does-not-exist-9 --x\n")
        put(a + "ok.desktop", "[Desktop Entry]\nExec=sh -c 'x'\n")
        put(a + "env.desktop", "[Desktop Entry]\nExec=env A=1 sh\n")
        put(a + "usb.desktop", "[Desktop Entry]\nExec=/media/usb/program\n")
        put(a + "nas.desktop", "[Desktop Entry]\nExec=/mnt/nas/program\n")
        put(a + "off.desktop", "[Desktop Entry]\nHidden=true\nExec=/usr/bin/does-not-exist-9\n")
        put(a + "none.desktop", "[Desktop Entry]\nName=x\n")
        put(a + "broken.desktop", "[Desktop Entry]\nExec=\"unclosed\n")
        put(a + "action.desktop", "[Desktop Entry]\nExec=sh\n[Desktop Action a]\nExec=/usr/bin/does-not-exist-9\n")
        i = self.items()
        self.assertEqual([os.path.basename(p) for p in i["autostart"].paths], ["gone.desktop"])
        self.assertFalse(i["autostart"].ticked)

    def test_spices(self):
        put(".config/cinnamon/spices/old@someone/old@someone.json")
        put(".config/cinnamon/spices/here@someone/here@someone.json")
        put(".local/share/cinnamon/applets/here@someone/metadata.json")
        put(".config/cinnamon/spices/calendar@cinnamon.org/1.json")
        put("usr/share/cinnamon/applets/calendar@cinnamon.org/metadata.json", base=self.sys)
        self.assertEqual([os.path.basename(p) for p in self.items()["spices"].paths], ["old@someone"])

    def test_flatpak(self):
        put(".var/app/org.gone.App/data/x")
        put(".var/app/org.here.App/data/x")
        os.makedirs(self.sys + "/var/lib/flatpak/app/org.here.App")
        i = self.items()
        self.assertEqual(list(i), ["flatpak:org.gone.App"])
        self.assertTrue(i["flatpak:org.gone.App"].personal)
        os.rename(self.sys + "/var/lib/flatpak/app", self.sys + "/moved")       # drive with the programs is missing
        os.symlink("/media/not-there/app", self.sys + "/var/lib/flatpak/app")
        self.assertEqual(self.items(), {})

    def test_flatpak_details(self):
        f = ".local/share/flatpak/"
        put(f + "app/org.here.App/current/x")
        put(f + "app/org.mozilla.firefox/current/x")
        put(f + "app/com.jetbrains.PyCharm/current/x")
        put(f + "app/org.busy.App/current/x")
        for a in ("org.here.App", "org.gone.App", "global"):
            put(f + "overrides/" + a, "[Context]\n")
        os.makedirs(HOME + "/" + f + "exports/share/applications")
        os.symlink("../../../app/org.gone.App/x.desktop", HOME + "/" + f + "exports/share/applications/org.gone.App.desktop")
        os.symlink("../../../app/org.here.App/current/x", HOME + "/" + f + "exports/share/applications/org.here.App.desktop")
        for a in ("org.here.App", "org.mozilla.firefox", "com.jetbrains.PyCharm", "org.busy.App"):
            put(".var/app/%s/cache/c/x" % a)
            put(".var/app/%s/data/mine" % a)
        put("var/lib/flatpak/overrides/org.gone.App", base=self.sys)
        put("var/lib/flatpak/overrides/org.here.App", base=self.sys)            # installed for the user only: still needed
        put("var/tmp/flatpak-cache-ABC/x", base=self.sys)
        os.utime(self.sys + "/var/tmp/flatpak-cache-ABC", (LONG_AGO, LONG_AGO))
        real, scan.flatpak_running = scan.flatpak_running, lambda: {"org.busy.App"}
        try:
            i = self.items()
            self.assertEqual(set(i), {"flatpak-permissions", "flatpak-cache:org.mozilla.firefox", "flatpak-caches", "flatpak-links",
                                      "flatpak-permissions-system", "flatpak-downloads"})
            self.assertEqual([os.path.basename(p) for p in i["flatpak-permissions-system"].details], ["org.gone.App"])
            self.assertEqual({k for k, v in i.items() if v.ticked}, {"flatpak-cache:org.mozilla.firefox", "flatpak-links"})
            r = self.go("flatpak-permissions", "flatpak-cache:org.mozilla.firefox", "flatpak-caches", "flatpak-links")
            self.assertEqual(r.errors, [])
        finally:
            scan.flatpak_running = real
        t = tree()
        for a in ("org.here.App", "org.mozilla.firefox", "com.jetbrains.PyCharm", "org.busy.App"):
            self.assertIn(".var/app/%s/data/mine" % a, t)
        self.assertEqual({p.split("/")[2] for p in t if p.endswith("cache/c/x")}, {"com.jetbrains.PyCharm", "org.busy.App"})
        self.assertEqual({p for p in t if p.startswith(f + "overrides/")}, {f + "overrides/global", f + "overrides/org.here.App"})
        self.assertEqual(os.listdir(HOME + "/" + f + "exports/share/applications"), ["org.here.App.desktop"])
        for p in ("app/org.here.App", "overrides/global", "exports/share/applications/org.here.App.desktop", "repo", "overrides", "db/x"):
            with self.assertRaises(safe.Refused, msg=p):
                safe.remove(HOME + "/" + f + p, True)

    def test_configs(self):
        put(".config/geany/geany.conf", old=True)
        os.utime(HOME + "/.config/geany", (LONG_AGO, LONG_AGO))
        put(".config/unknown/x", old=True)
        self.assertEqual(list(self.items()), ["config:Geany"])
        put(".local/share/applications/g.desktop", "[Desktop Entry]\nExec=/home/x/geany.AppImage\n")
        self.assertNotIn("config:Geany", self.items())


class Caches(Base):
    def test_defaults(self):
        put(".cache/thumbnails/large/a.png")
        put(".cache/mozilla/firefox/abc.default/cache2/x")
        put(".xsession-errors.old")
        keep = [put(p, old=True) for p in (".cache/rclone/vfs/not-uploaded", ".cache/JetBrains/history", ".cache/dconf/user",
                                           ".mozilla/firefox/abc.default/logins.json")]
        fresh = put(".cache/used/x")
        stale = put(".cache/unused/x", old=True)
        os.utime(os.path.dirname(stale), (LONG_AGO, LONG_AGO))
        r = self.go()
        self.assertEqual(r.errors, [])
        self.assertGreater(r.freed, 0)
        self.assertTrue(all(map(os.path.exists, keep + [fresh, stale])))
        self.assertTrue(os.path.isdir(HOME + "/.cache/thumbnails") and not os.listdir(HOME + "/.cache/thumbnails"))
        self.assertFalse(os.path.exists(HOME + "/.cache/mozilla/firefox/abc.default"))
        self.assertEqual(self.trash(), set())
        self.go("old-caches")
        self.assertTrue(os.path.exists(fresh) and not os.path.exists(stale))

    def test_running_browser(self):
        c = put(".cache/mozilla/firefox/abc.default/cache2/x")
        chosen = [i for i in self.items().values()]
        scan.processes = lambda: [["/usr/lib/firefox/firefox"]]
        i = self.items()["cache:Firefox"]
        self.assertTrue(i.busy and not i.ticked)
        r = clean.clean(chosen)                      # started between search and click
        self.assertTrue(os.path.exists(c) and r.errors)

    def test_trash_first(self):
        put(".local/share/Trash/files/old.txt")
        put(".local/share/Trash/info/old.txt.trashinfo")
        put(".config/monterra-player/settings.json")
        self.go("monterra-player", "trash")
        self.assertEqual(self.trash(), {"monterra-player"})        # emptied, but the new one is still there


class System(Base):
    def test_packages(self):
        me = os.uname().release
        self.dpkg("\n".join(["ii |bash", "rc |linux-image-6.8.0-31-generic", "rc |linux-image-" + me, "rc |linux-headers-" + me,
                             "rc |mysql-server-8.0", "rc |tool", "rc |takes-data", "rc |bad;rm"]))
        put("var/lib/dpkg/info/takes-data.postrm", "rm -rf /var/lib/takes-data", base=self.sys)
        i = self.items()
        self.assertEqual((i["kernels"].details, i["packages"].details), (["linux-image-6.8.0-31-generic"], ["tool"]))
        self.assertFalse(i["packages"].ticked or i["kernels"].ticked)

    def test_root_script(self):
        a = scan.Item("a", "system", "log", "A", root=["true", "echo hi"], size=5)
        b = scan.Item("b", "system", "log", "B", root=["echo why >&2; false", "true"], size=7)
        real, clean.ROOT = clean.ROOT, ["/bin/sh", "-c"]
        try:
            r = clean.Result()
            clean.run_root([a, b], r)
            self.assertEqual((r.done, r.freed, r.errors), (["a"], 5, [("B", "why")]))
            clean.ROOT = ["/bin/sh", "-c", "exit 126"]
            r = clean.Result()
            clean.run_root([a], r)
            self.assertTrue(r.cancelled and not r.done)
        finally:
            clean.ROOT = real

    def test_apt(self):
        put("var/cache/apt/archives/a_1.deb", "x" * 9000, base=self.sys)
        i = self.items()["apt"]
        self.assertGreater(i.size, 8000)
        self.assertFalse(i.ticked)


if __name__ == "__main__":
    if os.getuid() == 0:
        sys.exit("not as root")
    try:
        unittest.main(verbosity=1)
    finally:
        shutil.rmtree(HOME, ignore_errors=True)
