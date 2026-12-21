#!/usr/bin/python3
"""LMG desktops overview (3 fingers up): dims the screen and shows the desktops with what is open on each.
Click a desktop to go there, + to add a clean one, x to close one (its windows move to the desktop before it). Esc closes."""
import os, re, subprocess, sys
import gi
gi.require_version("Gtk", "3.0"); gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, Gdk, GLib

def sh(*a):
    try: return subprocess.run(list(a), capture_output=True, text=True, timeout=5).stdout
    except Exception: return ""

def tr(en, fa):
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import lmgcommon
        return lmgcommon._rtl(fa) if lmgcommon.current_language() == "fa" else en
    except Exception: return en

def desktops():
    """[(index, name, current)] from wmctrl -d."""
    out = []
    for ln in sh("wmctrl", "-d").splitlines():
        m = re.match(r"(\d+)\s+([*-])\s+.*?\s{2}(.*)$", ln)
        if m: out.append((int(m.group(1)), m.group(3).strip() or "", m.group(2) == "*"))
    return out

def windows():
    """{desktop: [(id, title)]} for normal windows (sticky -1 is skipped)."""
    res = {}
    for ln in sh("wmctrl", "-l").splitlines():
        p = ln.split(None, 3)
        if len(p) < 4: continue
        wid, d, title = p[0], int(p[1]), p[3]
        if d < 0 or title in ("Desktop", "xfce4-panel", "LMG Sidebar") or title.startswith("LMG Overview"): continue
        res.setdefault(d, []).append((wid, title))
    return res

def set_count(n): sh("xdotool", "set_num_desktops", str(max(1, n)))

def close_desktop(i, count):
    """Windows of desktop i go to the desktop before it; later desktops shift down; one fewer desktop."""
    w = windows(); target = max(0, i - 1)
    for wid, _t in w.get(i, []): sh("wmctrl", "-i", "-r", wid, "-t", str(target))
    for d in sorted(k for k in w if k > i):
        for wid, _t in w[d]: sh("wmctrl", "-i", "-r", wid, "-t", str(d - 1))
    set_count(count - 1)
    cur = int(next((d for d, _n, c in desktops() if c), 0))
    if cur >= count - 1: sh("wmctrl", "-s", str(count - 2))

CSS = b"""
window.ov { background: rgba(0,0,0,0.62); }
.card { background: rgba(255,255,255,0.10); border: 2px solid rgba(255,255,255,0.18); border-radius: 14px; padding: 14px; }
.card.cur { border-color: #4da3ff; background: rgba(77,163,255,0.18); }
.card:hover { background: rgba(255,255,255,0.20); }
.ttl { color: white; font-weight: bold; font-size: 14px; }
.app { color: rgba(255,255,255,0.8); font-size: 11px; }
.add { background: rgba(255,255,255,0.06); border: 2px dashed rgba(255,255,255,0.35); border-radius: 14px; color: white; font-size: 34px; }
.add:hover { background: rgba(255,255,255,0.18); }
.x { background: transparent; border: none; color: rgba(255,255,255,0.7); padding: 0 6px; }
.x:hover { color: #ff6b6b; }
"""

class Overview(Gtk.Window):
    def __init__(self):
        super().__init__(title="LMG Overview"); self.get_style_context().add_class("ov")
        scr = self.get_screen(); vis = scr.get_rgba_visual()
        if vis: self.set_visual(vis)
        self.set_app_paintable(True); self.set_decorated(False); self.set_skip_taskbar_hint(True); self.set_keep_above(True)
        self.fullscreen()
        css = Gtk.CssProvider(); css.load_from_data(CSS); Gtk.StyleContext.add_provider_for_screen(scr, css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.connect("key-press-event", lambda w, e: self.destroy() if e.keyval == Gdk.KEY_Escape else None)
        self.connect("button-press-event", lambda w, e: None)
        self.box = Gtk.Box(spacing=18, halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER); self.add(self.box)
        self.refresh()

    def refresh(self):
        for c in self.box.get_children(): c.destroy()
        ds = desktops(); w = windows()
        for i, name, cur in ds:
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6); card.set_size_request(210, 170); card.get_style_context().add_class("card")
            if cur: card.get_style_context().add_class("cur")
            top = Gtk.Box(); lab = Gtk.Label(label=tr("Desktop %d" % (i + 1), "دسکتاپ %d" % (i + 1)), xalign=0); lab.get_style_context().add_class("ttl")
            top.pack_start(lab, True, True, 0)
            if len(ds) > 1:
                x = Gtk.Button(label="✕"); x.get_style_context().add_class("x"); x.connect("clicked", lambda b, i=i, n=len(ds): (close_desktop(i, n), self.refresh()))
                top.pack_end(x, False, False, 0)
            card.pack_start(top, False, False, 0)
            items = w.get(i, [])
            if not items:
                e = Gtk.Label(label=tr("Empty", "خالی"), xalign=0); e.get_style_context().add_class("app"); card.pack_start(e, False, False, 0)
            for _wid, title in items[:6]:
                l = Gtk.Label(label=(title[:28] + "…") if len(title) > 28 else title, xalign=0); l.get_style_context().add_class("app"); card.pack_start(l, False, False, 0)
            ev = Gtk.EventBox(); ev.add(card); ev.connect("button-release-event", lambda _w, _e, i=i: self.go(i)); self.box.pack_start(ev, False, False, 0)
        add = Gtk.Button(label="+"); add.get_style_context().add_class("add"); add.set_size_request(120, 170)
        add.set_tooltip_text(tr("Add desktop", "افزودن دسکتاپ"))
        add.connect("clicked", self.add_desktop); self.box.pack_start(add, False, False, 0)
        self.box.show_all()

    def leave(self, then):
        """Take the dim layer off the screen FIRST, then change desktop: switching with it still mapped left a ghost of the old windows on the new desktop."""
        self.hide(); GLib.timeout_add(180, lambda: (then(), GLib.timeout_add(120, self.destroy), False)[2])

    def go(self, i):
        self.leave(lambda: sh("wmctrl", "-s", str(i)))

    def add_desktop(self, _b):
        n = len(desktops()); set_count(n + 1)
        self.leave(lambda: sh("wmctrl", "-s", str(n)))

def single_instance():
    """The gesture can fire twice: a second start closes the first one instead of stacking another layer on it (it also works as a toggle)."""
    import fcntl, signal
    path = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "lmg-overview.pid")
    try:
        old = int(open(path).read())
        if old != os.getpid() and "lmg_overview" in open("/proc/%d/cmdline" % old).read():
            os.kill(old, signal.SIGTERM); return False
    except Exception: pass
    open(path, "w").write(str(os.getpid())); return True

def main():
    if not single_instance(): return
    import signal; signal.signal(signal.SIGTERM, lambda *a: Gtk.main_quit())
    w = Overview(); w.connect("destroy", Gtk.main_quit); w.show_all(); w.present(); Gtk.main()

if __name__ == "__main__": main()
