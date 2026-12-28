# Monterra Cleaner – the window, in the layout of the Monterra family
# License: GPL-3.0-or-later
import os
import sys
import threading

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
os.environ["GDK_BACKEND"] = "wayland"          # the import below opens the display already
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk, Pango  # noqa: E402
del os.environ["GDK_BACKEND"]                  # not for the programs started from here

from . import VERSION, safe  # noqa: E402
from .app import group_name, what  # noqa: E402
from .clean import clean  # noqa: E402
from .scan import scan  # noqa: E402
from .texts import _, fmt_size, many  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
APP_ID = "io.github.planetblogger.MonterraCleaner"
NAME = "Monterra Cleaner"
GROUPS = ("monterra", "apps", "flatpak", "cache", "system")
WIDTH = 720
MAX_LINES = 400                                # paths shown per item


def css(widget, *classes):
    for c in classes:
        widget.get_style_context().add_class(c)
    return widget


def label(text, *classes, wrap=True, width=70, **kw):
    lab = Gtk.Label(label=text, xalign=0.0, **kw)
    if wrap:
        lab.set_line_wrap(True)
        lab.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        lab.set_max_width_chars(width)
    return css(lab, *classes)


def rounded(cr, w, h, r):
    cr.new_sub_path()
    cr.arc(w - r, r, r, -1.5708, 0)
    cr.arc(w - r, h - r, r, 0, 1.5708)
    cr.arc(r, h - r, r, 1.5708, 3.1416)
    cr.arc(r, r, r, 3.1416, 4.7124)
    cr.close_path()


class Picture(Gtk.DrawingArea):
    """Picture in target size, sharp on every scale; radius for the hero picture"""

    def __init__(self, path, w, h, radius=0):
        super().__init__(valign=Gtk.Align.CENTER)
        self.w, self.h, self.radius = w, h, radius
        self.set_size_request(w, h)
        self.connect("draw", self._draw)
        self.connect("notify::scale-factor", lambda *_a: self.load(self.path))
        self.load(path)

    def load(self, path):
        self.path = path
        k = self.get_scale_factor()
        try:
            _fmt, pw, ph = GdkPixbuf.Pixbuf.get_file_info(path)
            f = max(self.w / pw, self.h / ph)
            self.pix = GdkPixbuf.Pixbuf.new_from_file_at_scale(path, round(pw * f * k), round(ph * f * k), True)
        except GLib.Error:
            self.pix = None
        self.queue_draw()

    def _draw(self, _w, cr):
        if not self.pix:
            return
        if self.radius:
            rounded(cr, self.w, self.h, self.radius)
            cr.clip()
        k = self.get_scale_factor()
        cr.scale(1 / k, 1 / k)
        Gdk.cairo_set_source_pixbuf(cr, self.pix, (self.w * k - self.pix.get_width()) / 2, (self.h * k - self.pix.get_height()) / 2)
        cr.paint()


def card_icon(name, size):
    return Picture(os.path.join(ROOT, "assets", "card-%s.svg" % name), size, size)


def sym(name):
    img = Gtk.Image.new_from_icon_name("monterra-cleaner-%s-symbolic" % name, Gtk.IconSize.MENU)
    img.set_pixel_size(16)
    return img


class Row(Gtk.ListBoxRow):
    def __init__(self, item, changed):
        super().__init__(selectable=False)
        self.item = item
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        h = Gtk.Box(spacing=12)
        self.check = Gtk.CheckButton(active=item.ticked, valign=Gtk.Align.CENTER, sensitive=not item.busy)
        self.check.get_accessible().set_name(item.title)
        self.check.connect("toggled", lambda w: (setattr(item, "ticked", w.get_active()), changed()))
        h.pack_start(self.check, False, False, 0)
        h.pack_start(card_icon(item.icon, 36), False, False, 0)
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, valign=Gtk.Align.CENTER)
        top = Gtk.Box(spacing=8)
        name = label(item.title, "mc-name", wrap=False)
        name.set_ellipsize(Pango.EllipsizeMode.END)
        top.pack_start(name, False, True, 0)
        if item.personal:
            top.pack_start(label(_("Personal"), "mc-pill", wrap=False, valign=Gtk.Align.CENTER), False, False, 0)
        v.pack_start(top, False, False, 0)
        v.pack_start(label(item.busy or item.text, "mc-small", width=58), False, False, 0)
        h.pack_start(v, True, True, 0)
        lines = what(item)
        right = many("%d entry", "%d entries", len(lines)) if not item.size else fmt_size(item.size)
        h.pack_start(label(right, "mc-size", wrap=False), False, False, 0)
        self.arrow = sym("right")
        b = css(Gtk.Button(relief=Gtk.ReliefStyle.NONE, valign=Gtk.Align.CENTER), "mc-flat")
        b.add(self.arrow)
        b.set_tooltip_text(_("Show what is removed"))
        b.get_accessible().set_name(_("Show what is removed"))
        b.connect("clicked", lambda *_a: self.unfold())
        h.pack_start(b, False, False, 0)
        outer.pack_start(h, False, False, 0)
        self.more = Gtk.Revealer(transition_duration=160)
        self.lines = lines
        outer.pack_start(self.more, False, False, 0)
        self.add(outer)

    def unfold(self):
        if not self.more.get_child():
            text = "\n".join(self.lines[:MAX_LINES])
            if len(self.lines) > MAX_LINES:
                text += "\n" + _("… and %d more") % (len(self.lines) - MAX_LINES)
            lab = label(text, "mc-paths", width=78, selectable=True, margin_top=8, margin_start=30, margin_bottom=2)
            lab.set_can_focus(False)
            self.more.add(lab)
            lab.show()
        on = not self.more.get_reveal_child()
        self.more.set_reveal_child(on)
        self.arrow.set_from_icon_name("monterra-cleaner-%s-symbolic" % ("down" if on else "right"), Gtk.IconSize.MENU)


class Window(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title=NAME)
        css(self, "mc-window")
        self.set_default_size(1070, 780)
        self.items, self.busy, self.result, self.problems = [], False, None, []
        self._header()
        body = css(Gtk.Box(), "mc-root")
        self.add(body)
        self._sidebar(body)
        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        body.pack_start(right, True, True, 0)
        self.pages = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=140)
        right.pack_start(self.pages, True, True, 0)
        self.bodies = {}
        for key in ("overview",) + GROUPS:
            sc = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin=30, margin_top=26)
            box.set_halign(Gtk.Align.START)
            box.set_size_request(WIDTH, -1)
            sc.add(box)
            self.bodies[key] = box
            self.pages.add_named(sc, key)
        self._bar(right)
        self._overview()
        self.connect("style-updated", lambda *_a: self.variant())
        self.connect("key-press-event", self.key)
        self.connect("delete-event", lambda *_a: self.busy == "clean")     # do not stop in the middle
        self.show_all()
        self._mode = None
        self.variant()
        self.nav.select_row(self.nav_rows["overview"])
        self.search()

    # -------------------------------------------------------------- frame
    def _header(self):
        hb = Gtk.HeaderBar(show_close_button=True, title=NAME)
        self.set_titlebar(hb)
        self.again = Gtk.Button()
        self.again.add(sym("refresh"))
        self.again.set_tooltip_text(_("Search again"))
        self.again.connect("clicked", lambda *_a: self.search())
        hb.pack_start(self.again)
        b = Gtk.MenuButton()
        b.add(sym("menu"))
        b.set_tooltip_text(_("Menu"))
        pop = Gtk.Popover()
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, margin=6)
        for text, cb in ((_("Open trash"), lambda: self.open("trash:///")), (_("Show protocol"), self.protocol),
                         (_("About Monterra Cleaner"), self.about)):
            m = Gtk.ModelButton(text=text)
            m.connect("clicked", lambda _w, cb=cb: cb())
            box.pack_start(m, False, False, 0)
        box.show_all()
        pop.add(box)
        b.set_popover(pop)
        hb.pack_end(b)

    def _sidebar(self, body):
        s = self.side = css(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4), "mc-sidebar")
        s.set_size_request(290, -1)          # room for the bold name of the chosen page
        brand = Gtk.Box(spacing=10, margin_bottom=18, margin_start=6)
        brand.pack_start(Picture(os.path.join(ROOT, "icons", "monterra-cleaner.svg"), 36, 36), False, False, 0)
        brand.pack_start(label(NAME, "mc-brand", wrap=False), False, False, 0)
        s.pack_start(brand, False, False, 0)
        self.nav = css(Gtk.ListBox(selection_mode=Gtk.SelectionMode.BROWSE), "mc-nav")
        self.nav_rows = {}
        for key in ("overview",) + GROUPS:
            row = Gtk.ListBoxRow()
            row.key = key
            h = css(Gtk.Box(spacing=10), "mc-step")
            h.pack_start(card_icon(key, 22), False, False, 0)
            h.pack_start(label(_("Overview") if key == "overview" else group_name(key), "mc-navname", wrap=False), True, True, 0)
            row.size = label("", "mc-navsize", wrap=False)
            h.pack_start(row.size, False, False, 0)
            row.add(h)
            self.nav.add(row)
            self.nav_rows[key] = row
        self.nav.connect("row-selected", lambda _b, r: r and self.pages.set_visible_child_name(r.key))
        s.pack_start(self.nav, False, False, 0)
        s.pack_end(label("Version " + VERSION, "mc-foot", wrap=False), False, False, 0)
        body.pack_start(s, False, False, 0)

    def _bar(self, right):
        self.bar = css(Gtk.Box(spacing=14), "mc-bar")
        self.sum = label("", "mc-name", wrap=False)
        self.hint = label("", "mc-small", wrap=False, no_show_all=True)
        self.hint.set_ellipsize(Pango.EllipsizeMode.END)
        self.hint.connect("notify::label", lambda w, _p: w.set_visible(bool(w.get_text())))
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1, valign=Gtk.Align.CENTER)
        v.pack_start(self.sum, False, False, 0)
        v.pack_start(self.hint, False, False, 0)
        self.progress = css(Gtk.ProgressBar(valign=Gtk.Align.CENTER, no_show_all=True), "mc-progress")
        self.bar.pack_start(v, True, True, 0)
        self.bar.pack_start(self.progress, True, True, 0)
        self.go = css(Gtk.Button(label=_("Clean up …"), valign=Gtk.Align.CENTER), "suggested-action", "mc-go")
        self.go.connect("clicked", lambda *_a: self.ask())
        self.bar.pack_end(self.go, False, False, 0)
        right.pack_end(self.bar, False, False, 0)

    def variant(self):
        c = self.get_style_context().get_color(Gtk.StateFlags.NORMAL)
        dark = 0.299 * c.red + 0.587 * c.green + 0.114 * c.blue > 0.5
        if dark == getattr(self, "_mode", None):
            return
        self._mode = dark
        ctx = self.side.get_style_context()
        ctx.remove_class("light" if dark else "dark")
        ctx.add_class("dark" if dark else "light")
        self.hero.load(os.path.join(ROOT, "assets", "hero-%s.jpg" % ("dark" if dark else "light")))

    # -------------------------------------------------------------- overview
    def _overview(self):
        b = self.bodies["overview"]
        self.hero = Picture(os.path.join(ROOT, "assets", "hero-light.jpg"), WIDTH, 160, 16)
        b.pack_start(self.hero, False, False, 0)
        self.head = label("", "mc-title", margin_top=12)
        self.sub = label("", "mc-desc", width=86)
        b.pack_start(self.head, False, False, 0)
        b.pack_start(self.sub, False, False, 0)
        self.note = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, margin_top=8)
        b.pack_start(self.note, False, False, 0)
        grid = Gtk.Grid(column_spacing=14, row_spacing=14, margin_top=12, column_homogeneous=True)
        self.cards = {}
        for n, (key, text) in enumerate((
                ("monterra", _("What removed Monterra programs and widgets left behind")),
                ("apps", _("Settings and menu entries without their program")),
                ("flatpak", _("Folders, caches and runtimes of Flatpak programs")),
                ("cache", _("Temporary files that are built again, and the trash")),
                ("system", _("Packages and logs – needs your password")))):
            c = css(Gtk.Button(), "mc-card")
            h = Gtk.Box(spacing=14)
            h.pack_start(card_icon(key, 40), False, False, 0)
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, valign=Gtk.Align.CENTER)
            v.pack_start(label(group_name(key), "mc-name", wrap=False), False, False, 0)
            v.pack_start(label(text, "mc-small", width=28), False, False, 0)
            c.size = label("", "mc-size", wrap=False)
            v.pack_start(c.size, False, False, 2)
            h.pack_start(v, True, True, 0)
            c.add(h)
            c.connect("clicked", lambda _w, key=key: self.nav.select_row(self.nav_rows[key]))
            grid.attach(c, n % 2, n // 2, 2 if key == "system" else 1, 1)
            self.cards[key] = c
        b.pack_start(grid, False, False, 0)
        safety = css(Gtk.Box(spacing=12, margin_top=14), "mc-note")
        safety.pack_start(card_icon("shield", 30), False, False, 0)
        safety.pack_start(label(_("Only things that belong to removed Monterra programs or are built again by themselves are ticked. "
                                  "Settings go to the trash, so you can put them back. Entries that may hold your own work are marked and never ticked for you."),
                                "mc-small", width=92), True, True, 0)
        b.pack_start(safety, False, False, 0)

    def show_note(self):
        for ch in self.note.get_children():
            ch.destroy()
        r = self.result
        if not r or self.busy:
            return
        good = not r.errors and not r.cancelled
        box = css(Gtk.Box(spacing=12), "mc-note", "good" if good else "bad")
        box.pack_start(card_icon("done" if good else "warning", 30), False, False, 0)
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, valign=Gtk.Align.CENTER)
        parts = []
        if r.freed:
            parts.append(_("%s freed.") % fmt_size(r.freed))
        if r.trashed:
            parts.append(_("%s moved to the trash – the space is free once you empty it.") % fmt_size(r.trashed))
        if r.cancelled:
            parts.append(_("System files were left alone because no password was entered."))
        v.pack_start(label(_("Cleaned up") if good else _("Not everything could be cleaned up"), "mc-name"), False, False, 0)
        if parts:
            v.pack_start(label(" ".join(parts), "mc-small", width=84), False, False, 0)
        for title, why in r.errors[:5]:
            v.pack_start(label("%s: %s" % (title, why), "mc-small", width=84, selectable=True), False, False, 0)
        if len(r.errors) > 5:
            v.pack_start(label(_("… and %d more") % (len(r.errors) - 5), "mc-small"), False, False, 0)
        box.pack_start(v, True, True, 0)
        self.note.pack_start(box, False, False, 0)
        self.note.show_all()

    # -------------------------------------------------------------- search
    def search(self):
        if self.busy:
            return
        self.set_busy("search")
        self.head.set_text(_("Searching …"))
        self.sub.set_text(_("Nothing is changed while searching."))
        self.problems = []

        def work():
            found = scan(self.problems.append)
            GLib.idle_add(self.found, found)
        threading.Thread(target=work, daemon=True).start()

    def found(self, items):
        self.items = items
        self.set_busy(False)
        for key in GROUPS:
            self.fill(key)
        self.changed()
        self.show_note()
        return False

    def set_busy(self, mode):
        self.busy = mode
        self.again.set_sensitive(not mode)
        for key in GROUPS:
            self.bodies[key].set_sensitive(not mode)
            self.cards[key].set_sensitive(not mode)
        self.go.set_sensitive(False)
        self.progress.set_visible(bool(mode))
        self.sum.set_text({"search": _("Searching …"), "clean": _("Cleaning up …")}.get(mode, ""))
        self.hint.set_text("")
        if mode:
            GLib.timeout_add(90, self.pulse, mode)

    def pulse(self, mode):
        if self.busy == mode == "search":
            self.progress.pulse()
            return True
        return False

    def fill(self, key):
        b = self.bodies[key]
        for ch in b.get_children():
            ch.destroy()
        items = [i for i in self.items if i.group == key]
        b.pack_start(label(group_name(key), "mc-title"), False, False, 0)
        b.pack_start(label({
            "monterra": _("Leftovers of Monterra programs, widgets and extensions that are no longer installed. "
                          "Whatever is still installed does not appear here."),
            "apps": _("Leftovers of other programs. They go to the trash; nothing is ticked, because only you know "
                      "whether you want to install a program again."),
            "cache": _("Deleted for good. Programs build these files again when they need them, but not the contents of the trash."),
            "flatpak": _("Folders of removed Flatpak programs go to the trash. Caches, unused runtimes and entries of the whole system "
                         "are deleted for good; the latter need your password."),
            "system": _("For the whole computer. You are asked for your password once.")}[key], "mc-desc", width=84,
            margin_bottom=8), False, False, 0)
        if not items:
            box = css(Gtk.Box(spacing=12), "mc-note", "good")
            box.pack_start(card_icon("done", 30), False, False, 0)
            box.pack_start(label(_("Everything is clean here."), "mc-name"), True, True, 0)
            b.pack_start(box, False, False, 0)
            b.show_all()
            return
        links = Gtk.Box(spacing=4)
        rows = []
        for text, on in ((_("Select all"), True), (_("Select none"), False)):
            w = css(Gtk.Button(label=text, relief=Gtk.ReliefStyle.NONE), "mc-flat", "mc-link")
            w.connect("clicked", lambda _w, on=on: [r.check.set_active(on) for r in rows
                                                    if not r.item.busy and not (on and r.item.personal)])
            links.pack_start(w, False, False, 0)
        b.pack_start(links, False, False, 0)
        box = css(Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE), "mc-list")
        for i in sorted(items, key=lambda i: i.personal):
            r = Row(i, self.changed)
            rows.append(r)
            box.add(r)
        box.connect("row-activated", lambda _b, r: r.unfold())
        b.pack_start(box, False, False, 0)
        if any(i.personal for i in items):
            b.pack_start(label(_("“Select all” leaves out personal entries."), "mc-small", margin_start=4), False, False, 0)
        b.show_all()

    def changed(self):
        chosen = [i for i in self.items if i.ticked]
        total = sum(i.size for i in chosen)
        self.sum.set_text(many("%d entry selected", "%d entries selected", len(chosen))
                          + (" · " + fmt_size(total) if total else ""))
        self.hint.set_text(_("Tick what you want to clean up") if not chosen and self.items else "")
        self.go.set_sensitive(bool(chosen) and not self.busy)
        for key in GROUPS:
            items = [i for i in self.items if i.group == key]
            space = sum(i.size for i in items)
            text = _("clean") if not items else fmt_size(space) if space else many("%d entry", "%d entries", len(items))
            self.nav_rows[key].size.set_text(text if items else "")
            self.cards[key].size.set_text(text)
        if not self.items:
            self.head.set_text(_("Everything is clean"))
            self.sub.set_text(_("No leftovers were found."))
        else:
            space = sum(i.size for i in self.items)
            left = [i for i in self.items if i.group == "monterra" and not i.personal]
            self.head.set_text(_("%s can be cleaned up") % fmt_size(space))
            self.sub.set_text((many("%d removed Monterra program or widget left something behind.",
                                    "%d removed Monterra programs or widgets left something behind.", len(left))
                               if left else _("From Monterra, only your own entries are still there.")
                               if any(i.group == "monterra" for i in self.items) else _("Monterra left nothing behind.")) + (
                "\n" + _("A part of the search failed – see the protocol.") if self.problems else ""))

    # -------------------------------------------------------------- clean up
    def ask(self):
        chosen = [i for i in self.items if i.ticked]
        user = [i for i in chosen if not i.root]
        parts = []
        for head, group in ((_("Into the trash:"), [i for i in user if not i.forever]),
                            (_("Deleted for good:"), [i for i in user if i.forever]),
                            (_("Deleted for good, with your password:"), [i for i in chosen if i.root])):
            if group:
                names = [_("Leftovers of %s") % i.title if i.group == "monterra" and not (i.personal or i.root) else i.title
                         for i in group]
                parts.append(head + "\n" + "\n".join("•  " + n for n in names[:8])
                             + ("\n•  " + _("… and %d more") % (len(names) - 8) if len(names) > 8 else ""))
        own = [i.title for i in chosen if i.personal]
        if own:
            parts.append(_("Among them are personal entries: %s.") % ", ".join(own))
        d = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION,
                              buttons=Gtk.ButtonsType.NONE, text=_("Clean up now?"))
        d.format_secondary_text("\n\n".join(parts))
        d.add_button(_("Cancel"), Gtk.ResponseType.CANCEL)
        css(d.add_button(_("Clean up"), Gtk.ResponseType.OK), "suggested-action")
        d.set_default_response(Gtk.ResponseType.CANCEL if own else Gtk.ResponseType.OK)
        ok = d.run() == Gtk.ResponseType.OK
        d.destroy()
        if ok:
            self.clean(chosen)

    def clean(self, chosen):
        self.result = None
        self.show_note()
        self.set_busy("clean")
        self.progress.set_fraction(0)

        def step(title, part):
            GLib.idle_add(lambda: (self.hint.set_text(title), self.progress.set_fraction(part)) and False)

        def work():
            try:
                r = clean(chosen, step)
            except Exception as e:             # noqa: BLE001
                from .clean import Result
                safe.log("clean up failed: %r" % e)
                r = Result()
                r.errors.append((_("Unexpected error"), str(e)))
            GLib.idle_add(finished, r)

        def finished(r):
            self.result = r
            self.busy = False
            self.nav.select_row(self.nav_rows["overview"])
            self.search()
            return False
        threading.Thread(target=work, daemon=True).start()

    # -------------------------------------------------------------- menu, keys
    def open(self, uri):
        try:
            Gtk.show_uri_on_window(self, uri, Gdk.CURRENT_TIME)
        except GLib.Error as e:
            safe.log("open %s: %s" % (uri, e.message))

    def protocol(self):
        safe.log("protocol opened")
        self.open(Gio.File.new_for_path(os.path.join(safe.OWN, "log.txt")).get_uri())

    def about(self):
        d = Gtk.AboutDialog(transient_for=self, modal=True, program_name=NAME, version=VERSION,
                            logo_icon_name="monterra-cleaner", license_type=Gtk.License.GPL_3_0,
                            comments=_("Removes leftovers without risk – part of the Monterra family"),
                            website="https://github.com/planetblogger/Monterra-Cleaner", website_label="GitHub")
        d.run()
        d.destroy()

    def key(self, _w, ev):
        ctrl = ev.state & Gdk.ModifierType.CONTROL_MASK
        if ev.keyval == Gdk.KEY_F5 or (ctrl and ev.keyval == Gdk.KEY_r):
            self.search()
        elif ctrl and ev.keyval in (Gdk.KEY_q, Gdk.KEY_w):
            self.close()
        else:
            return False
        return True


def no_wayland():
    """no window possible: say it in the terminal and as a notification"""
    text = _("Monterra Cleaner needs the Wayland session. Choose “Cinnamon (Wayland)” on the login screen.")
    print(text, file=sys.stderr)
    try:
        Gio.bus_get_sync(Gio.BusType.SESSION, None).call_sync(
            "org.freedesktop.Notifications", "/org/freedesktop/Notifications", "org.freedesktop.Notifications", "Notify",
            GLib.Variant("(susssasa{sv}i)", (NAME, 0, "monterra-cleaner", NAME, text, [], {}, -1)), None, 0, 2000, None)
    except GLib.Error:
        pass
    return 1


def run():
    GLib.set_prgname("monterra-cleaner")       # Wayland finds the menu entry and its icon by this name
    GLib.set_application_name(NAME)
    if not Gdk.Display.get_default():
        return no_wayland()
    app = Gtk.Application(application_id=APP_ID)

    def activate(_a):
        if app.get_active_window():
            app.get_active_window().present()
            return
        Gtk.IconTheme.get_default().append_search_path(os.path.join(ROOT, "icons"))
        prov = Gtk.CssProvider()
        prov.load_from_path(os.path.join(ROOT, "monterra_cleaner", "style.css"))
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        Window(app).present()
    app.connect("activate", activate)
    return app.run(None)
