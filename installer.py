#!/usr/bin/python3
# Monterra Cleaner – graphical installer; the work is done by install.sh
# License: GPL-3.0-or-later
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
from monterra_cleaner import VERSION  # noqa: E402
from monterra_cleaner.texts import LANG  # noqa: E402
from monterra_cleaner.window import Gdk, Gio, GLib, Gtk, Picture, css, label  # noqa: E402

APP = os.path.expanduser("~/.local/share/monterra-cleaner")
T = {
    "en": {"title": "Set up Monterra Cleaner", "lang": "Language",
           "text": "Removes what programs leave behind – first of all removed programs and widgets of the Monterra family. "
                   "Nothing is removed without your confirmation.",
           "install": "Install", "update": "Update", "remove": "Remove", "close": "Close", "start": "Open Monterra Cleaner",
           "new": "Version %s – no password needed", "old": "Version %s is installed – this is version %s",
           "done": "Monterra Cleaner is ready. You will find it in the menu under Administration.",
           "removed": "Monterra Cleaner has been removed completely.", "fail": "That did not work"},
    "de": {"title": "Monterra Cleaner einrichten", "lang": "Sprache",
           "text": "Entfernt, was Programme zurücklassen – vor allem entfernte Programme und Widgets der Monterra-Reihe. "
                   "Ohne deine Bestätigung wird nichts gelöscht.",
           "install": "Installieren", "update": "Aktualisieren", "remove": "Entfernen", "close": "Schließen",
           "start": "Monterra Cleaner öffnen", "new": "Version %s – ohne Passwort",
           "old": "Installiert ist Version %s – dies ist Version %s",
           "done": "Monterra Cleaner ist bereit. Du findest ihn im Menü unter Systemverwaltung.",
           "removed": "Monterra Cleaner wurde vollständig entfernt.", "fail": "Das hat nicht geklappt"},
    "es": {"title": "Configurar Monterra Cleaner", "lang": "Idioma",
           "text": "Elimina lo que dejan los programas, sobre todo los programas y widgets de la familia Monterra ya eliminados. "
                   "No se borra nada sin tu confirmación.",
           "install": "Instalar", "update": "Actualizar", "remove": "Eliminar", "close": "Cerrar",
           "start": "Abrir Monterra Cleaner", "new": "Versión %s, sin contraseña",
           "old": "Está instalada la versión %s; esta es la versión %s",
           "done": "Monterra Cleaner está listo. Lo encontrarás en el menú, en Administración.",
           "removed": "Monterra Cleaner se ha eliminado por completo.", "fail": "No ha funcionado"},
}


def installed():
    try:
        with open(os.path.join(APP, "monterra_cleaner", "__init__.py"), encoding="utf-8") as f:
            return re.search(r'VERSION = "([^"]+)"', f.read()).group(1)
    except (OSError, AttributeError):
        return None


class Installer(Gtk.Window):
    def __init__(self):
        super().__init__(resizable=False)
        css(self, "mc-window")
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_icon_from_file(os.path.join(HERE, "icons", "monterra-cleaner.svg"))
        self.hb = Gtk.HeaderBar(show_close_button=True)
        self.set_titlebar(self.hb)
        self.lang = LANG
        self.connect("destroy", Gtk.main_quit)
        self.build()

    def build(self):
        t = T[self.lang]
        if self.get_child():
            self.get_child().destroy()
        self.hb.set_title(t["title"])
        b = css(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin=24), "mc-root")
        self.add(b)
        c = self.get_style_context().get_color(Gtk.StateFlags.NORMAL)
        dark = c.red + c.green + c.blue > 1.5
        b.pack_start(Picture(os.path.join(HERE, "assets", "hero-%s.jpg" % ("dark" if dark else "light")), 600, 167, 16), False, False, 0)
        b.pack_start(label("Monterra Cleaner", "mc-title", margin_top=6), False, False, 0)
        self.text = label(t["text"], "mc-desc", width=72)
        b.pack_start(self.text, False, False, 0)
        old = installed()
        self.info = label(t["old"] % (old, VERSION) if old else t["new"] % VERSION, "mc-small")
        b.pack_start(self.info, False, False, 0)
        self.box = h = Gtk.Box(spacing=10, margin_top=8)
        c = Gtk.ComboBoxText(tooltip_text=t["lang"])
        for k, n in (("de", "Deutsch"), ("en", "English"), ("es", "Español")):
            c.append(k, n)
        c.set_active_id(self.lang)
        c.connect("changed", lambda w: (setattr(self, "lang", w.get_active_id()), GLib.idle_add(self.build)))
        h.pack_start(c, False, False, 0)
        go = css(Gtk.Button(label=t["update"] if old else t["install"]), "suggested-action")
        go.connect("clicked", lambda *_a: self.run("--text"))
        h.pack_end(go, False, False, 0)
        rm = Gtk.Button(label=t["remove"], sensitive=bool(old))
        rm.connect("clicked", lambda *_a: self.run("--remove"))
        h.pack_end(rm, False, False, 0)
        b.pack_start(h, False, False, 0)
        self.show_all()
        go.grab_focus()
        return False

    def run(self, arg):
        self.box.set_sensitive(False)
        p = Gio.Subprocess.new(["bash", os.path.join(HERE, "install.sh"), "--lang=" + self.lang, arg],
                               Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_MERGE)

        def done(q, res):
            t = T[self.lang]
            _ok, out, _err = q.communicate_utf8_finish(res)
            good, rm = q.get_exit_status() == 0, arg == "--remove"
            self.info.hide()
            self.text.set_text(t["removed" if rm else "done"] if good else t["fail"] + ":\n" + (out or ""))
            for w in self.box.get_children():
                w.destroy()
            self.box.set_sensitive(True)
            c = Gtk.Button(label=t["close"])
            c.connect("clicked", lambda *_a: self.destroy())
            self.box.pack_end(c, False, False, 0)
            if good and not rm:
                s = css(Gtk.Button(label=t["start"]), "suggested-action")
                s.connect("clicked", lambda *_a: (subprocess.Popen([os.path.expanduser("~/.local/bin/monterra-cleaner")],
                                                                   start_new_session=True), self.destroy()))
                self.box.pack_end(s, False, False, 0)
            self.box.show_all()
        p.communicate_utf8_async(None, None, done)


if __name__ == "__main__":
    GLib.set_prgname("monterra-cleaner-installer")
    prov = Gtk.CssProvider()
    prov.load_from_path(os.path.join(HERE, "monterra_cleaner", "style.css"))
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    Installer()
    Gtk.main()
