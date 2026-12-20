#!/usr/bin/python3
"""LMG Search (Win+S): one box for everything, like Windows. Apps first, a line, then settings and services (choosing one opens that page),
then folders and files from the whole disk (plocate's index, so it costs nothing while idle)."""
import os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gi
gi.require_version("Gtk", "3.0"); gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, Gdk, GLib, Gio
from lmgcommon import load_settings, init_i18n, load_css, spawn

def tr(en, fa):
    try:
        import lmgcommon
        return lmgcommon._rtl(fa) if lmgcommon.current_language() == "fa" else en
    except Exception: return en

# ---------- what can be found ----------
def settings_index():
    """[(title, subtitle, icon, words, command)] for every LMG Settings page and Minesword Services tool."""
    out = []
    try:
        import lmg_settings
        for key, icon, title, words in lmg_settings.CATS:
            out.append((title, tr("LMG Settings", "تنظیمات LMG"), icon, words, ["lmg-settings", key]))
    except Exception as e: print("lmg-search: settings index", e)
    try:
        import services_tools, services_extra
        for key, icon, name, rows in services_tools.GROUPS:
            out.append((name, tr("Minesword Services", "سرویس‌های ماینسورد"), icon, "", ["lmg-services", key]))
            for en, fa, den, dfa, _k, _p, _c in rows:
                out.append((tr(en, fa), name, icon, en + " " + fa + " " + den, ["lmg-services", key]))
        for key, name in services_extra.NAMES.items():
            if key not in dict((g[0], 1) for g in services_tools.GROUPS): out.append((name, tr("Minesword Services", "سرویس‌های ماینسورد"), "applications-system-symbolic", "", ["lmg-services", key]))
    except Exception as e: print("lmg-search: services index", e)
    return out

def match(q, text):
    """Every word of the query appears in the text."""
    text = text.lower()
    return all(w in text for w in q.lower().split())

def find_apps(q, limit=8):
    seen = set(); out = []
    ids = [i for grp in Gio.DesktopAppInfo.search(q) for i in grp]
    for i in ids:
        try: a = Gio.DesktopAppInfo.new(i)
        except Exception: a = None                      # a menu entry that disappeared: skip it, do not lose the whole search
        if a and a.should_show() and i not in seen:
            seen.add(i); out.append(a)
        if len(out) >= limit: break
    return out

OK_ROOTS = ("/home/", "/media/", "/mnt/", "/run/media/", "/root/")

def find_files(q, limit=20):
    try: r = subprocess.run(["plocate", "-i", "-b", "-l", "200", "--"] + q.split()[:1], capture_output=True, text=True, timeout=3)
    except Exception: return []
    words = [w.lower() for w in q.split()]; out = []
    for p in r.stdout.splitlines():
        if not p.startswith(OK_ROOTS) or "/." in p or "/.cache/" in p: continue
        if not all(w in p.lower() for w in words): continue
        out.append(p)
        if len(out) >= limit: break
    return out

CSS = b"""
window.srch { background: #0c1424; border-radius: 14px; border: 1px solid rgba(255,255,255,0.14); }
.srch entry { font-size: 17px; padding: 10px 14px; margin: 12px; border-radius: 10px; }
.srch list { background: transparent; }
.srch row { padding: 6px 12px; border-radius: 8px; margin: 0 8px; }
.srch row:selected { background: rgba(77,163,255,0.30); }
.hd { color: rgba(255,255,255,0.55); font-size: 11px; padding: 8px 18px 2px; }
.sub { color: rgba(255,255,255,0.55); font-size: 11px; }
"""

class Search(Gtk.Window):
    def __init__(self, text=""):
        super().__init__(type=Gtk.WindowType.TOPLEVEL, title="LMG Search"); self.get_style_context().add_class("srch")
        self.set_decorated(False); self.set_skip_taskbar_hint(True); self.set_keep_above(True); self.set_size_request(640, 520); self.set_resizable(False)
        self.set_position(Gtk.WindowPosition.CENTER); self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        css = Gtk.CssProvider(); css.load_from_data(CSS); Gtk.StyleContext.add_provider_for_screen(self.get_screen(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); self.add(v)
        self.entry = Gtk.SearchEntry(placeholder_text=tr("Search apps, settings, files…", "جستجوی برنامه، تنظیمات، فایل…")); v.pack_start(self.entry, False, False, 0)
        sc = Gtk.ScrolledWindow(); sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC); sc.set_min_content_height(400); sc.set_propagate_natural_height(False); sc.set_kinetic_scrolling(True); v.pack_start(sc, True, True, 0)
        self.list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE, activate_on_single_click=True); self.list.set_adjustment(sc.get_vadjustment()); sc.add(self.list)
        self.list.connect("row-activated", lambda _l, r: self.open_row(r))
        self.index = None; self.tid = 0
        self.entry.connect("search-changed", self.changed); self.entry.connect("key-press-event", self.on_key)
        self.connect("focus-out-event", lambda *a: GLib.timeout_add(150, self.maybe_close) and False)
        self.connect("key-press-event", lambda w, e: self.destroy() if e.keyval == Gdk.KEY_Escape else None)
        if text: self.entry.set_text(text)
        self.show_all(); self.entry.grab_focus(); self.entry.set_position(-1)

    def maybe_close(self):
        if not self.is_active(): self.destroy()
        return False

    def changed(self, _e):
        if self.tid: GLib.source_remove(self.tid)
        self.tid = GLib.timeout_add(140, self.run)

    def on_key(self, _w, e):
        rows = [r for r in self.list.get_children() if r.get_selectable()]
        if not rows: return False
        cur = self.list.get_selected_row(); i = rows.index(cur) if cur in rows else -1
        if e.keyval == Gdk.KEY_Down: self.pick(rows[min(len(rows) - 1, i + 1)]); return True
        if e.keyval == Gdk.KEY_Up: self.pick(rows[max(0, i - 1)]); return True
        if e.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            self.open_row(cur or rows[0]); return True
        return False

    def pick(self, row):
        self.list.select_row(row)
        adj = self.list.get_adjustment()
        a = row.get_allocation()
        if adj and a.height:
            if a.y < adj.get_value(): adj.set_value(a.y - 4)
            elif a.y + a.height > adj.get_value() + adj.get_page_size(): adj.set_value(a.y + a.height - adj.get_page_size() + 4)

    def add_header(self, text):
        r = Gtk.ListBoxRow(selectable=False, activatable=False); l = Gtk.Label(label=text, xalign=0); l.get_style_context().add_class("hd"); r.add(l); self.list.add(r)

    def add_line(self):
        r = Gtk.ListBoxRow(selectable=False, activatable=False); r.add(Gtk.Separator()); self.list.add(r)

    def add_item(self, title, sub, icon, action):
        r = Gtk.ListBoxRow(); r.action = action
        h = Gtk.Box(spacing=12)
        img = Gtk.Image.new_from_gicon(icon, Gtk.IconSize.LARGE_TOOLBAR) if isinstance(icon, Gio.Icon) else Gtk.Image.new_from_icon_name(icon or "application-x-executable", Gtk.IconSize.LARGE_TOOLBAR)
        h.pack_start(img, False, False, 0)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); col.pack_start(Gtk.Label(label=title, xalign=0, ellipsize=3), False, False, 0)
        if sub:
            s = Gtk.Label(label=sub, xalign=0, ellipsize=3); s.get_style_context().add_class("sub"); col.pack_start(s, False, False, 0)
        h.pack_start(col, True, True, 0); r.add(h); self.list.add(r)

    def run(self):
        self.tid = 0
        for c in self.list.get_children(): c.destroy()
        q = self.entry.get_text().strip()
        if not q: return False
        if self.index is None: self.index = settings_index()
        shown = False
        try: apps = find_apps(q)
        except Exception: apps = []
        if apps:
            self.add_header(tr("Apps", "برنامه‌ها"))
            for a in apps: self.add_item(a.get_display_name(), a.get_description() or "", a.get_icon(), ("app", a)); shown = True
        sets = [x for x in self.index if match(q, x[0] + " " + x[3])][:8]
        if sets:
            if shown: self.add_line()
            self.add_header(tr("Settings and services", "تنظیمات و سرویس‌ها"))
            for title, sub, icon, _w, cmd in sets: self.add_item(title, sub, icon, ("cmd", cmd)); shown = True
        files = find_files(q)
        if files:
            if shown: self.add_line()
            self.add_header(tr("Folders and files", "پوشه‌ها و فایل‌ها"))
            for p in files:
                ct = "inode/directory" if os.path.isdir(p) else (Gio.content_type_guess(p, None)[0] or "text/plain")
                self.add_item(os.path.basename(p), os.path.dirname(p), Gio.content_type_get_icon(ct), ("open", p)); shown = True
        if not shown:
            self.add_header(tr("Nothing found", "چیزی پیدا نشد"))
        self.list.show_all()
        rows = [r for r in self.list.get_children() if r.get_selectable()]
        if rows: self.list.select_row(rows[0])
        return False

    def open_row(self, row):
        act = getattr(row, "action", None)
        if not act: return
        kind, val = act
        if kind == "app":
            try: val.launch([], None)
            except Exception as e: print("lmg-search: launch", e)
        elif kind == "cmd": spawn(val)
        elif kind == "open": spawn(["xdg-open", val])
        self.destroy()

def main():
    s = load_settings(); init_i18n(s); load_css()
    w = Search(" ".join(sys.argv[1:])); w.connect("destroy", Gtk.main_quit); Gtk.main()

if __name__ == "__main__": main()
