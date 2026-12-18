#!/usr/bin/python3
"""LMG Alt+Tab: a window switcher with live previews. Started by the Alt+Tab shortcut (one process per use, nothing stays in memory).
  lmg-alttab        next window      lmg-alttab back     previous window
Keep Alt held and press Tab to move on; let go of Alt to switch. Esc cancels."""
import os, re, subprocess, sys
import gi
gi.require_version("Gtk", "3.0"); gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, Gdk, GLib, GdkPixbuf

def sh(*a):
    try: return subprocess.run(list(a), capture_output=True, text=True, timeout=4).stdout
    except Exception: return ""

def xid(s): return int(s, 16)

def window_list():
    """[(id, title)] of the windows on this desktop, most recently used first (pure data, easy to test)."""
    cur = re.search(r"=\s*(\d+)", sh("xprop", "-root", "_NET_CURRENT_DESKTOP")); cur = int(cur.group(1)) if cur else 0
    titles = {}
    for ln in sh("wmctrl", "-l").splitlines():
        p = ln.split(None, 3)
        if len(p) >= 3:
            try: titles[xid(p[0])] = (int(p[1]), p[3] if len(p) > 3 else "")
            except ValueError: pass
    st = re.findall(r"0x[0-9a-fA-F]+", sh("xprop", "-root", "_NET_CLIENT_LIST_STACKING"))
    order = [xid(w) for w in reversed(st)]
    out = []
    for w in order:
        if w not in titles: continue
        d, title = titles[w]
        if d not in (cur, -1): continue
        info = sh("xprop", "-id", hex(w), "_NET_WM_STATE", "_NET_WM_WINDOW_TYPE")
        if "SKIP_TASKBAR" in info or "_NET_WM_WINDOW_TYPE_DOCK" in info or "_NET_WM_WINDOW_TYPE_DESKTOP" in info: continue
        if title in ("Desktop", "xfce4-panel", "LMG Sidebar", "LMG Alt Tab"): continue
        out.append((w, title))
    return out

CSS = b"""
window.at { background: rgba(10,16,32,0.88); border-radius: 16px; border: 1px solid rgba(255,255,255,0.15); }
.tile { padding: 10px; border-radius: 12px; border: 2px solid transparent; }
.tile.sel { background: rgba(77,163,255,0.28); border-color: #4da3ff; }
.tt { color: white; font-size: 12px; }
"""

def thumb(win_id, maxw=220, maxh=140):
    """A scaled picture of the window (needs the compositor, which keeps every window's pixels); None when it cannot be read."""
    try:
        d = Gdk.Display.get_default()
        from gi.repository import GdkX11
        gw = GdkX11.X11Window.foreign_new_for_display(d, win_id)
        if gw is None: return None
        w, h = gw.get_width(), gw.get_height()
        if w < 8 or h < 8: return None
        pb = Gdk.pixbuf_get_from_window(gw, 0, 0, w, h)
        if pb is None: return None
        s = min(maxw / w, maxh / h, 1.0)
        return pb.scale_simple(max(1, int(w * s)), max(1, int(h * s)), GdkPixbuf.InterpType.BILINEAR)
    except Exception: return None

class Switcher(Gtk.Window):
    def __init__(self, wins, step):
        super().__init__(type=Gtk.WindowType.POPUP, title="LMG Alt Tab"); self.get_style_context().add_class("at")
        self.wins = wins; self.sel = (step % len(wins)) if len(wins) > 1 else 0
        scr = self.get_screen(); vis = scr.get_rgba_visual()
        if vis: self.set_visual(vis)
        self.set_app_paintable(True); self.set_position(Gtk.WindowPosition.CENTER)
        css = Gtk.CssProvider(); css.load_from_data(CSS); Gtk.StyleContext.add_provider_for_screen(scr, css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        box = Gtk.Box(spacing=8); box.set_border_width(12); self.add(box); self.tiles = []
        for wid, title in wins[:8]:
            t = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6); t.get_style_context().add_class("tile")
            pb = thumb(wid)
            img = Gtk.Image.new_from_pixbuf(pb) if pb else Gtk.Image.new_from_icon_name("application-x-executable", Gtk.IconSize.DIALOG)
            img.set_size_request(220, 140); t.pack_start(img, False, False, 0)
            lab = Gtk.Label(label=(title[:30] + "…") if len(title) > 30 else title); lab.get_style_context().add_class("tt"); t.pack_start(lab, False, False, 0)
            box.pack_start(t, False, False, 0); self.tiles.append(t)
        self.paint(); self.show_all()
        self.connect("key-press-event", self.on_key)
        self.tick = GLib.timeout_add(60, self.poll)

    def paint(self):
        for i, t in enumerate(self.tiles):
            (t.get_style_context().add_class if i == self.sel else t.get_style_context().remove_class)("sel")

    def move(self_, d):
        n = min(len(self_.wins), 8); self_.sel = (self_.sel + d) % n; self_.paint()

    def on_key(self, _w, e):
        k = e.keyval
        if k in (Gdk.KEY_Tab, Gdk.KEY_Right): self.move(-1 if e.state & Gdk.ModifierType.SHIFT_MASK else 1)
        elif k in (Gdk.KEY_ISO_Left_Tab, Gdk.KEY_Left): self.move(-1)
        elif k == Gdk.KEY_Escape: self.finish(False)
        elif k in (Gdk.KEY_Return, Gdk.KEY_KP_Enter): self.finish(True)
        return True

    def poll(self):
        """Alt let go (or never held): switch."""
        seat = Gdk.Display.get_default().get_default_seat(); dev = seat.get_pointer()
        _w, _x, _y, mask = self.get_screen().get_root_window().get_device_position(dev)
        if not (mask & Gdk.ModifierType.MOD1_MASK): self.finish(True); return False
        return True

    def finish(self, go):
        if getattr(self, "done", False): return
        self.done = True
        if go and self.wins: sh("wmctrl", "-i", "-a", hex(self.wins[self.sel][0]))
        self.destroy(); Gtk.main_quit()

def main():
    back = len(sys.argv) > 1 and sys.argv[1] == "back"
    wins = window_list()
    if len(wins) < 2:
        if wins: sh("wmctrl", "-i", "-a", hex(wins[0][0]))
        return 0
    s = Switcher(wins, -1 if back else 1)
    for _ in range(10):                       # the shortcut can still be releasing the keyboard
        seat = Gdk.Display.get_default().get_default_seat()
        if seat.grab(s.get_window(), Gdk.SeatCapabilities.KEYBOARD, True, None, None, None) == Gdk.GrabStatus.SUCCESS: break
        import time; time.sleep(0.03)
    GLib.timeout_add(8000, lambda: (s.finish(False), False)[1])      # never stay on screen
    Gtk.main(); return 0

if __name__ == "__main__": sys.exit(main())
