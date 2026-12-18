#!/usr/bin/python3
"""LMG OS sidebar: hot edge (right or left), slide animation, pin (dock/overlay), 60+ widgets you choose and order (sidebar_widgets / sidebar_layout), widgets that float on the desktop."""
import os, subprocess, sys, time
sys.path.insert(0, "/usr/lib/lmg")
from lmgcommon import *
import psutil
import cairo
from gi.repository import GdkPixbuf
try:
    gi.require_version("GdkX11", "3.0")
    from gi.repository import GdkX11
except Exception:
    GdkX11 = None

TASKBAR_FALLBACK = 0
import sidebar_layout as SL
import sidebar_widgets as SW
Graph = SW.Graph

class FloatWin(Gtk.Window):
    """A widget that lives on the desktop instead of in the sidebar; drag it anywhere, its place is remembered."""
    def __init__(self, host, wid, wd, x, y, width):
        super().__init__(type=Gtk.WindowType.TOPLEVEL, title="LMG widget")
        self.host, self.wid, self.wd = host, wid, wd
        self.set_decorated(False); self.set_resizable(False); self.set_keep_below(True); self.stick(); self.set_skip_taskbar_hint(True); self.set_skip_pager_hint(True)
        self.set_app_paintable(True)
        vis = self.get_screen().get_rgba_visual()
        if vis is not None: self.set_visual(vis)
        self.get_style_context().add_class("lmg-float")
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK); self.connect("button-press-event", self.on_press); self.add(wd.root)
        self.set_size_request(max(180, width - 40), -1); self.move(x, y); self._sv = 0
        self.connect("configure-event", self.on_conf); self.show_all()
    def on_press(self, w, ev):
        # a press that no child (button, entry, slider...) used: drag the whole widget
        if ev.button == 1 and not isinstance(self.get_focus(), (Gtk.Entry, Gtk.TextView)):
            self.begin_move_drag(1, int(ev.x_root), int(ev.y_root), ev.time)
            return True
        return False
    def on_conf(self, *_):
        if self._sv: GLib.source_remove(self._sv)
        self._sv = GLib.timeout_add(600, self.save); return False
    def save(self):
        self._sv = 0; x, y = self.get_position(); self.host.float_moved(self.wid, x, y); return False

class Sidebar(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.TOPLEVEL, title="LMG Sidebar")
        self.s = load_settings(); self._mtime = self._conf_mtime()
        self.known = set(SW.REG); self.cfg = SL.load(self.known); self._lmtime = self._layout_mtime()
        self.W = self.cfg["width"]; self.side = self.cfg["side"]
        self.set_decorated(False); self.set_resizable(False); self.set_keep_above(True); self.stick()
        self.set_skip_taskbar_hint(True); self.set_skip_pager_hint(True); self.set_accept_focus(False)
        self.set_type_hint(Gdk.WindowTypeHint.DOCK)
        self.shown = False; self.anim = 0; self.leave_t = None; self.strut_on = False; self.tick = 0
        self.pinned = bool(self.s.get("sidebar_pinned")); self.bar_w = []; self.floats = {}
        self.geom()
        self.set_size_request(self.W, self.hgt); self.set_default_size(self.W, self.hgt)
        self.get_style_context().add_class("lmg-sidebar")
        self.build()
        self.sync_floats()
        GLib.timeout_add(90, self.poll)
        GLib.timeout_add_seconds(1, self.sample)
        if self.pinned: self.show_panel(animate=False)

    # ---------- geometry ----------
    def geom(self):
        d = Gdk.Display.get_default(); mon = d.get_primary_monitor() or d.get_monitor(0)
        g = mon.get_geometry(); wa = mon.get_workarea()
        self.sx, self.sw = g.x, g.width; self.y0 = wa.y; self.hgt = max(300, wa.height)
        # a floating taskbar (island / dock) is not full width: the sidebar then runs the whole height of the screen instead of stopping above the gap the taskbar leaves
        try:
            import json
            if json.load(open(os.path.expanduser("~/.config/lmg/look/look.json"))).get("panel_style", "bar") in ("island", "dock"):
                self.y0 = g.y; self.hgt = max(300, g.height)
        except Exception: pass
        # never wider than a third of the screen, so a small screen can never push the panel outside
        self.W = min(self.cfg["width"], max(SL.MIN_W, self.sw // 3 if self.sw < 3 * SL.MAX_W else SL.MAX_W))
    def cur_w(self): return self.W
    def x_shown(self): return SL.geometry(self.side, self.W, self.sx, self.sw, self.y0, self.hgt, True)[0]
    def x_hidden(self): return SL.geometry(self.side, self.W, self.sx, self.sw, self.y0, self.hgt, False)[0]

    # ---------- ui ----------
    def build(self):
        for c in self.get_children(): self.remove(c)
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8); root.set_border_width(12); self.add(root)
        top = Gtk.Box(spacing=6)
        try:
            pb = GdkPixbuf.Pixbuf.new_from_file_at_size(SHARE + "/branding/logo-main.png", 30, 30); self.logo = Gtk.Image.new_from_pixbuf(pb); top.pack_start(self.logo, False, False, 0)
        except Exception: self.logo = None
        nm = Gtk.Label(label="LMG OS"); nm.get_style_context().add_class("lmg-title"); top.pack_start(nm, False, False, 0)
        self.pin = Gtk.ToggleButton(); self.pin.set_tooltip_text(t("sb_pin")); self.pin.get_style_context().add_class("lmg-pin")
        self.pin.add(self._icon(["view-pin-symbolic", "starred-symbolic", "emblem-favorite-symbolic"], t("sb_pin")))
        self.pin.set_active(self.pinned); self.pin.connect("toggled", self.on_pin)
        st = Gtk.Button(); st.set_tooltip_text(t("sb_settings")); st.add(Gtk.Image.new_from_icon_name("preferences-system-symbolic", Gtk.IconSize.BUTTON))
        st.connect("clicked", lambda *_: launch_app(["lmg-control-panel", "settings"]))
        ed = Gtk.Button(); ed.set_tooltip_text(SW.tr("Edit widgets", "ویرایش ویجت‌ها")); ed.add(Gtk.Image.new_from_icon_name("document-edit-symbolic", Gtk.IconSize.BUTTON)); ed.connect("clicked", lambda *_: launch_app(["lmg-sidebar-edit"]))
        for _b in (self.pin, st, ed): _b.get_style_context().add_class("lmg-hbtn")
        top.pack_end(self.pin, False, False, 0); top.pack_end(st, False, False, 0); top.pack_end(ed, False, False, 0)
        root.pack_start(top, False, False, 0); root.pack_start(Gtk.Separator(), False, False, 0)
        # the widgets scroll when they are more than the screen is high; they can never make the panel wider or taller than the screen
        sc = Gtk.ScrolledWindow(); sc.set_policy(Gtk.PolicyType.EXTERNAL, Gtk.PolicyType.AUTOMATIC)    # EXTERNAL: a widget that is too wide is clipped, it can never push the panel out of the screen; sc.set_propagate_natural_width(False); sc.set_propagate_natural_height(False); sc.set_min_content_width(max(120, self.W - 70))
        sc.set_shadow_type(Gtk.ShadowType.NONE); box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8); sc.add(box); root.pack_start(sc, True, True, 0)
        self.bar_w = []
        for wid in SL.ids(self.cfg, "bar"):
            try: wd = SW.REG[wid]["make"]()
            except Exception as e: print("lmg: widget", wid, "failed:", e, file=sys.stderr); continue
            self.bar_w.append((wid, wd, 0)); box.pack_start(wd.root, False, False, 0)
        tm = Gtk.Label(label=f"{TEAM}  ·  LMG OS {VERSION}"); tm.get_style_context().add_class("lmg-team"); tm.set_ellipsize(3); root.pack_start(tm, False, False, 0)
        self.set_size_request(self.W, self.hgt)
        root.show_all(); self.update_widgets(force=True)

    def sync_floats(self):
        want = {w["id"]: w for w in self.cfg["widgets"] if w["where"] == "desktop"}
        for wid in list(self.floats):
            if wid not in want: self.floats.pop(wid).destroy()
        for wid, e in want.items():
            if wid in self.floats: continue
            try: wd = SW.REG[wid]["make"]()
            except Exception as ex: print("lmg: widget", wid, "failed:", ex, file=sys.stderr); continue
            fw = FloatWin(self, wid, wd, e.get("x", 80), e.get("y", 120), self.W); self.floats[wid] = fw; wd.update()

    def float_moved(self, wid, x, y):
        SL.place(self.cfg, wid, x, y)
        try: SL.save(self.cfg, self.known); self._lmtime = self._layout_mtime()
        except Exception: pass

    def _layout_mtime(self):
        try: return os.stat(SL.PATH).st_mtime
        except Exception: return 0

    def _icon(self, names, fallback):
        th = Gtk.IconTheme.get_default()
        for n in names:
            if th.has_icon(n): return Gtk.Image.new_from_icon_name(n, Gtk.IconSize.BUTTON)
        return Gtk.Label(label=fallback)

    # ---------- behaviour ----------
    def _conf_mtime(self):
        try: return os.stat(CONF).st_mtime
        except Exception: return 0

    def update_widgets(self, force=False):
        """Each widget is refreshed at its own pace (`every` seconds); widgets that have nothing to show (no battery...) are left out."""
        def run(wd, last):
            if force or self.tick - last >= wd.every:
                try: wd.update()
                except Exception: pass
                return self.tick
            return last
        self.bar_w = [(wid, wd, run(wd, last)) if self.shown or force else (wid, wd, last) for wid, wd, last in self.bar_w]
        for wid, wd, last in self.bar_w: wd.root.set_visible(not wd.hidden)
        for fw in self.floats.values():
            try: fw.wd.update(); fw.wd.root.set_visible(not fw.wd.hidden)
            except Exception: pass

    def sample(self):
        self.tick += 1
        if self.shown and self.logo is not None and not self.s.get("light_mode"):
            import math; self._ph = getattr(self, "_ph", 0.0) + 0.9; self.logo.set_opacity(0.8 + 0.2 * math.sin(self._ph))
        if self.shown or self.floats: self.update_widgets()
        return True

    def on_pin(self, btn):
        self.pinned = btn.get_active(); self.s["sidebar_pinned"] = self.pinned; save_settings(self.s); self._mtime = self._conf_mtime()
        self.apply_strut()

    def apply_strut(self):
        want = self.pinned and self.s.get("sidebar_mode", "dock") == "dock" and self.shown
        if want == self.strut_on and not want: return
        win = self.get_window()
        if not (win and GdkX11 and isinstance(win, GdkX11.X11Window)): return
        xid = win.get_xid(); w = self.cur_w(); L_, R_ = (w, 0) if self.side == "left" else (0, w)
        vals = (f"{L_},{R_},0,0,{self.y0 if L_ else 0},{self.y0 + self.hgt if L_ else 0},{self.y0 if R_ else 0},{self.y0 + self.hgt if R_ else 0},0,0,0,0") if want else "0,0,0,0,0,0,0,0,0,0,0,0"
        v4 = f"{L_},{R_},0,0" if want else "0,0,0,0"
        try:
            subprocess.run(["xprop", "-id", str(xid), "-format", "_NET_WM_STRUT_PARTIAL", "32c", "-set", "_NET_WM_STRUT_PARTIAL", vals], timeout=3, capture_output=True)
            subprocess.run(["xprop", "-id", str(xid), "-format", "_NET_WM_STRUT", "32c", "-set", "_NET_WM_STRUT", v4], timeout=3, capture_output=True)
        except Exception: pass
        self.strut_on = want

    def animate_to(self, x_to, done=None):
        if self.anim: GLib.source_remove(self.anim); self.anim = 0
        x_from = self.get_position()[0]; light = bool(self.s.get("light_mode")); t0 = time.time(); dur = 0.0 if light else 0.20
        def step():
            p = 1.0 if dur == 0 else min(1.0, (time.time() - t0) / dur)
            e = 1 - (1 - p) ** 3
            self.move(int(x_from + (x_to - x_from) * e), self.y0)
            if p >= 1.0:
                self.anim = 0
                if done: done()
                return False
            return True
        self.anim = GLib.timeout_add(12, step)

    def show_panel(self, animate=True):
        if self.shown: return
        self.geom(); self.set_size_request(self.W, self.hgt); self.show_all(); self.resize(self.W, self.hgt)
        self.move(self.x_hidden(), self.y0); self.shown = True
        GLib.idle_add(self.apply_strut)
        GLib.idle_add(self.fit_edge)
        if animate: self.animate_to(self.x_shown(), self.fit_edge)
        else: self.move(self.x_shown(), self.y0)
        self.update_widgets(force=True)

    def fit_edge(self):
        """After the window got its real size, put its edge exactly on the screen edge."""
        if self.shown and not self.anim:
            self.resize(self.W, self.hgt); self.move(self.x_shown(), self.y0)
        return False

    def hide_panel(self):
        if not self.shown: return
        self.shown = False
        def fin(): self.hide(); self.apply_strut()
        self.animate_to(self.x_hidden(), fin)

    def reload_layout(self):
        self.cfg = SL.load(self.known); self._lmtime = self._layout_mtime(); self.side = self.cfg["side"]; self.geom()
        was = self.shown; self.build(); self.sync_floats()
        for fw in self.floats.values(): fw.set_size_request(max(180, self.W - 40), -1)
        if was: self.show_all(); self.resize(self.W, self.hgt); self.move(self.x_shown(), self.y0); self.apply_strut()

    def poll(self):
        m = self._conf_mtime()
        if m != self._mtime:
            self._mtime = m; self.s = load_settings(); p = bool(self.s.get("sidebar_pinned"))
            if p != self.pinned:
                self.pinned = p; self.pin.handler_block_by_func(self.on_pin); self.pin.set_active(p); self.pin.handler_unblock_by_func(self.on_pin)
                if p: self.show_panel()
            self.apply_strut()
        lm = self._layout_mtime()
        if lm != self._lmtime:
            try: self.reload_layout()
            except Exception as e: print("lmg: sidebar layout reload failed:", e, file=sys.stderr)
        if not self.s.get("sidebar_enabled", True):
            if self.shown:
                self.shown = False; self.hide(); self.apply_strut()
            return True
        disp = Gdk.Display.get_default(); seat = disp.get_default_seat()
        if not seat: return True
        _s, x, y = seat.get_pointer().get_position()
        edge_x = self.sx if self.side == "left" else self.sx + self.sw
        in_edge = (x <= edge_x) if self.side == "left" else (x >= edge_x - 1)
        in_edge = in_edge and self.y0 <= y <= self.y0 + self.hgt
        in_panel = self.shown and ((x <= self.sx + self.cur_w() + 4) if self.side == "left" else (x >= edge_x - self.cur_w() - 4))
        if in_edge and not self.shown: self.show_panel()
        if self.shown and not self.pinned:
            if in_panel: self.leave_t = None
            else:
                if self.leave_t is None: self.leave_t = time.time()
                elif time.time() - self.leave_t > 0.45 and not self.has_modal(): self.leave_t = None; self.hide_panel()
        if self.pinned and not self.shown: self.show_panel()
        return True

    def has_modal(self):
        return any(w is not self and w.get_visible() and w.get_modal() for w in Gtk.Window.list_toplevels())

_LOCK = None
def take_lock():
    """Only one sidebar per session: whoever holds this lock shows it (the desktop layer, or this program on its own)."""
    global _LOCK
    import fcntl
    try:
        f = open(os.path.join(os.environ.get("XDG_RUNTIME_DIR") or "/tmp", "lmg-sidebar.lock"), "a")
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB); _LOCK = f; return True
    except Exception:
        return False

def _layer_running():
    try: return subprocess.run(["pgrep", "-u", str(os.getuid()), "-f", "lmg/desktop_layer.py"], capture_output=True).returncode == 0
    except Exception: return False

def _lock_taken_elsewhere():
    global _LOCK
    if take_lock():          # nobody had it: put it back for now
        try: _LOCK.close()
        except Exception: pass
        _LOCK = None; return False
    return True

def main():
    s = load_settings(); init_i18n(s)
    if s.get("desktop_folders", True):
        # The desktop layer shows the sidebar too (one program instead of two, ~25 MB less RAM). Give it time; if it never does, run alone.
        t0 = time.time(); gone = 0
        while time.time() - t0 < 60:
            if _lock_taken_elsewhere(): sys.exit(0)
            gone = 0 if _layer_running() else gone + 1
            if gone >= 4: break
            time.sleep(1)
    if not take_lock(): sys.exit(0)
    load_css()
    sb = Sidebar()
    import lowmem; lowmem.start()
    Gtk.main()

if __name__ == "__main__":
    main()
