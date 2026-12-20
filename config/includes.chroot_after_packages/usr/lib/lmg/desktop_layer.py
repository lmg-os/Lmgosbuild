#!/usr/bin/python3
"""LMG OS desktop layer: the icons on the desktop, with Android-style folders.
- Drop an app on the middle of another app: they become a folder (translucent tile, neon blue edge, mini icons).
- Drop it near the corner of a cell: it only moves there.
- Click a folder: it opens in the middle of the screen with an animation; scroll with the wheel or the bar on its edge.
The layer is a transparent window that only takes mouse input where an icon is, so xfdesktop (wallpaper, right-click menu) keeps working under it."""
import os, sys, subprocess, math, time, json
sys.path.insert(0, "/usr/lib/lmg")
import gi
gi.require_version("Gtk", "3.0"); gi.require_version("Gdk", "3.0"); gi.require_version("Pango", "1.0"); gi.require_version("PangoCairo", "1.0")
from gi.repository import Gtk, Gdk, GLib, Gio, GdkPixbuf, Pango, PangoCairo
import cairo
import dfmodel
from lmgcommon import load_settings, init_i18n, load_css, launch_ctx, launch_app

CW, CH, ICON, MX, MY = 104, 108, 48, 14, 14
SIZES = {"small": (88, 94, 38), "medium": (104, 108, 48), "large": (128, 132, 68)}
VIEW_PATH = os.environ.get("LMG_DESKTOP_VIEW") or os.path.expanduser("~/.config/lmg/desktop-view.json")
def load_view():
    v = {"show": True, "size": "medium", "auto": False}
    try: v.update(json.load(open(VIEW_PATH)))
    except Exception: pass
    if v["size"] not in SIZES: v["size"] = "medium"
    return v
def save_view(v):
    try:
        os.makedirs(os.path.dirname(VIEW_PATH), exist_ok=True); json.dump(v, open(VIEW_PATH, "w"))
    except OSError: pass
def apply_size(name):
    global CW, CH, ICON
    CW, CH, ICON = SIZES.get(name, SIZES["medium"])
apply_size(load_view()["size"])
try:
    import look_engine as _LE
    _T = _LE.tint
except Exception:
    _T = lambda c: c
NEON = _T((0.15, 0.72, 1.0))
FILL = _T((0.55, 0.75, 1.0))
_LOOK = os.path.expanduser("~/.config/lmg/look/look.json"); _LOOK_M = [0]
def retint():
    """Re-read the accent when the look changed (the theme is applied while this layer keeps running): folder frames follow at once."""
    global NEON, FILL
    try: m = os.stat(_LOOK).st_mtime
    except OSError: return False
    if m == _LOOK_M[0]: return False
    first = _LOOK_M[0] == 0; _LOOK_M[0] = m
    if first: return False
    try:
        _LE._TINT[0] = None
        NEON = _T((0.15, 0.72, 1.0)); FILL = _T((0.55, 0.75, 1.0))
    except Exception: return False
    return True
FA = (os.environ.get("LC_ALL") or os.environ.get("LANGUAGE") or os.environ.get("LANG") or "").startswith("fa")
STR = {"tip_app": ("Program - double-click to open", "برنامه - برای باز کردن دوبار کلیک کنید"), "tip_items": ("{} items", "{} مورد"), "tip_mod": ("Modified", "تغییر"), "tip_folder": ("Group - click to open", "گروه - برای باز کردن کلیک کنید"), "open": ("Open", "باز کردن"), "open_sel": ("Open {} items", "باز کردن {} مورد"), "trash_sel": ("Move {} items to trash", "انتقال {} مورد به سطل زباله"), "rename": ("Rename", "تغییر نام"), "ungroup": ("Ungroup folder", "باز کردن پوشه (حذف گروه)"),
       "trash": ("Move to Trash", "انتقال به سطل زباله"), "out": ("Take out of folder", "بیرون آوردن از پوشه"),
       "cut": ("Cut", "برش"), "copy": ("Copy", "کپی"), "paste": ("Paste", "چسباندن"), "new_folder": ("New Folder", "پوشه جدید"), "new_file": ("New Empty File", "فایل خالی جدید"),
       "new_name": ("New Folder", "پوشه جدید"), "new_fname": ("New File", "فایل جدید"), "term": ("Open Terminal Here", "باز کردن ترمینال اینجا"), "appearance": ("Change Wallpaper and Appearance", "تغییر تصویر زمینه و ظاهر"),
       "display": ("Display Settings", "تنظیمات نمایشگر"), "show_fm": ("Open Desktop Folder in Files", "باز کردن پوشه‌ی دسکتاپ در فایل‌ها"), "refresh": ("Refresh", "تازه‌سازی"), "rename_file": ("Rename", "تغییر نام"),
       "copy_path": ("Copy Path", "کپی مسیر"),
       "view": ("View", "نمایش"), "show_icons": ("Show desktop icons", "نمایش آیکون‌های دسکتاپ"), "size_s": ("Small icons", "آیکون‌های کوچک"), "size_m": ("Medium icons", "آیکون‌های متوسط"),
       "size_l": ("Large icons", "آیکون‌های بزرگ"), "auto": ("Auto arrange icons", "مرتب‌سازی خودکار آیکون‌ها"), "sort": ("Sort by", "مرتب‌سازی بر اساس"), "s_name": ("Name", "نام"),
       "s_type": ("Type", "نوع"), "s_date": ("Date modified", "تاریخ تغییر"), "s_size": ("Size", "حجم"), "new": ("New", "جدید"), "props": ("Properties", "ویژگی‌ها"),
       "open_with": ("Open With...", "باز کردن با..."), "link": ("Create Shortcut", "ساخت میانبر"), "personalize": ("Personalize (LMG Customize)", "شخصی‌سازی (LMG Customize)"),
       "settings": ("LMG Settings", "تنظیمات LMG"), "p_name": ("Name", "نام"), "p_type": ("Type", "نوع"), "p_where": ("Location", "مکان"), "p_size": ("Size", "حجم"),
       "p_mod": ("Modified", "تغییر"), "p_acc": ("Accessed", "دسترسی"), "p_perm": ("Permissions", "مجوزها"), "p_cmd": ("Command", "دستور"), "p_close": ("Close", "بستن"),
       "p_items": ("items inside", "مورد داخل"), "p_prog": ("Program", "برنامه"), "name": ("Folder name", "نام پوشه"), "ok": ("OK", "تأیید"), "cancel": ("Cancel", "لغو")}
def tr(k): return STR[k][1 if FA else 0]
def ease_out_back(t):
    c1 = 1.5; t -= 1; return 1 + (c1 + 1) * t ** 3 + c1 * t ** 2
def ease_out(t): return 1 - (1 - t) ** 3
def desktop_dir():
    try:
        import subprocess
        d = subprocess.run(["xdg-user-dir", "DESKTOP"], capture_output=True, text=True, timeout=5).stdout.strip()
        if d and d != os.path.expanduser("~"): return d
    except Exception: pass
    return os.path.expanduser("~/Desktop")
def unique_name(d, name):
    if not os.path.lexists(os.path.join(d, name)): return name
    base, ext = os.path.splitext(name); i = 1
    while os.path.lexists(os.path.join(d, "%s (%d)%s" % (base, i, ext))): i += 1
    return "%s (%d)%s" % (base, i, ext)
DESK = os.environ.get("LMG_DESKTOP_DIR") or desktop_dir()
STATE = os.environ.get("LMG_DFOLDERS_STATE") or os.path.expanduser("~/.config/lmg/desktop-folders.json")

_icons = {}
def icon_pb(name, size):
    k = (name, size)
    if k in _icons: return _icons[k]
    pb = None
    try:
        if name and os.path.isabs(name): pb = GdkPixbuf.Pixbuf.new_from_file_at_size(name, size, size)
        elif name: pb = Gtk.IconTheme.get_default().load_icon(name, size, Gtk.IconLookupFlags.FORCE_SIZE)
    except Exception: pb = None
    if pb is None:
        try: pb = Gtk.IconTheme.get_default().load_icon("application-x-executable", size, Gtk.IconLookupFlags.FORCE_SIZE)
        except Exception: pb = None
    _icons[k] = pb; return pb

class Entry:
    """One file on the Desktop: an app (.desktop), a folder or any file."""
    def __init__(self, fname):
        self.file = fname; self.path = os.path.join(DESK, fname); self.icon = None; self.name = fname; self.app = None
        if fname.endswith(".desktop"):
            self.exec = None
            try:
                kf = GLib.KeyFile(); kf.load_from_file(self.path, GLib.KeyFileFlags.NONE)
                self.name = kf.get_locale_string("Desktop Entry", "Name", None) or fname[:-8]
                self.icon = kf.get_string("Desktop Entry", "Icon"); self.exec = kf.get_string("Desktop Entry", "Exec")
            except Exception: self.name = fname[:-8]
            try: self.app = Gio.DesktopAppInfo.new_from_filename(self.path)
            except Exception: self.app = None
        else:
            try:
                info = Gio.File.new_for_path(self.path).query_info("standard::icon,standard::display-name", 0, None)
                self.name = info.get_display_name(); ic = info.get_icon()
                names = ic.get_names() if hasattr(ic, "get_names") else []
                th = Gtk.IconTheme.get_default()
                for n in names:
                    if th.has_icon(n): self.icon = n; break
            except Exception: pass
    def tip(self):
        """Text shown when the mouse rests on the icon: what it is, what it does, size and date."""
        import datetime
        L = [self.name]
        try:
            if self.file.endswith(".desktop"):
                kf = GLib.KeyFile(); kf.load_from_file(self.path, GLib.KeyFileFlags.NONE)
                for key in ("Comment", "GenericName"):
                    v = kf.get_locale_string("Desktop Entry", key, None)
                    if v and v != self.name: L.append(v); break
                L.append(tr("tip_app"))
            else:
                info = Gio.File.new_for_path(self.path).query_info("standard::content-type,standard::size,time::modified,standard::type", 0, None)
                ct = info.get_content_type() or ""; L.append(Gio.content_type_get_description(ct) if ct else "")
                if info.get_file_type() != Gio.FileType.DIRECTORY: L.append(GLib.format_size(info.get_size()))
                else:
                    try: L.append(tr("tip_items").format(len(os.listdir(self.path))))
                    except Exception: pass
                mt = info.get_modification_date_time()
                if mt: L.append(tr("tip_mod") + " " + datetime.datetime.fromtimestamp(mt.to_unix()).strftime("%Y-%m-%d %H:%M"))
        except Exception: pass
        return "\n".join(x for x in L if x)
    def launch(self):
        try:
            if self.app is not None: self.app.launch([], launch_ctx())
            elif getattr(self, "exec", None):
                import re; launch_app(re.sub(r"%[a-zA-Z]", "", self.exec).strip())
            else: Gio.AppInfo.launch_default_for_uri(Gio.File.new_for_path(self.path).get_uri(), launch_ctx())
        except Exception as e: print("launch failed", self.path, e, file=sys.stderr)

def list_entries():
    try: names = sorted(f for f in os.listdir(DESK) if not f.startswith("."))
    except OSError: names = []
    return names

def text(cr, s, cx, y, w, size=10, rgba=(1, 1, 1, 1), lines=2, shadow=True):
    lay = PangoCairo.create_layout(cr)
    lay.set_font_description(Pango.FontDescription("Sans %s" % size)); lay.set_width(int(w * Pango.SCALE))
    lay.set_wrap(Pango.WrapMode.WORD_CHAR); lay.set_ellipsize(Pango.EllipsizeMode.END); lay.set_height(-lines)
    lay.set_alignment(Pango.Alignment.CENTER); lay.set_text(s, -1)
    if shadow:
        cr.set_source_rgba(0, 0, 0, 0.75); cr.move_to(cx - w / 2 + 1, y + 1); PangoCairo.show_layout(cr, lay)
    cr.set_source_rgba(*rgba); cr.move_to(cx - w / 2, y); PangoCairo.show_layout(cr, lay)
    return lay.get_pixel_size()[1]

def rrect(cr, x, y, w, h, r):
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0); cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi); cr.arc(x + r, y + r, r, math.pi, 1.5 * math.pi); cr.close_path()

def draw_icon(cr, pb, cx, cy, size, scale=1.0, alpha=1.0):
    if pb is None: return
    s = size * scale / max(pb.get_width(), 1)
    cr.save(); cr.translate(cx - pb.get_width() * s / 2, cy - pb.get_height() * s / 2); cr.scale(s, s)
    Gdk.cairo_set_source_pixbuf(cr, pb, 0, 0); cr.paint_with_alpha(alpha); cr.restore()

def folder_tile(cr, cx, cy, size, icons, scale=1.0, glow=0.0):
    """The closed folder: translucent tile, neon blue edge, up to 9 mini icons."""
    s = size * scale; x, y = cx - s / 2, cy - s / 2
    if glow > 0:
        for i, a in ((10, .05), (7, .09), (4, .14)):
            rrect(cr, x - i * glow, y - i * glow, s + 2 * i * glow, s + 2 * i * glow, s * .28 + i * glow); cr.set_source_rgba(*NEON, a * glow * 2); cr.fill()
    rrect(cr, x, y, s, s, s * .28); cr.set_source_rgba(*FILL, 0.16); cr.fill_preserve()
    cr.set_source_rgba(*NEON, 0.95); cr.set_line_width(2); cr.stroke()
    n = min(9, len(icons)); g = s / 3.5; ox, oy = cx - g * 1.5 + g / 2 - g / 2 * 0, cy - g * 1.5
    for i in range(n):
        r, c = divmod(i, 3)
        draw_icon(cr, icons[i], cx + (c - 1) * g, cy + (r - 1) * g, g * .86, 1.0)

class Layer(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.TOPLEVEL, title="LMG Desktop")
        self.set_decorated(False); self.set_skip_taskbar_hint(True); self.set_skip_pager_hint(True); self.set_accept_focus(False); self.set_focus_on_map(False)
        # a normal window kept below all others (not a DESKTOP-type one: xfdesktop raises itself over those on a click and the icons would vanish)
        self.set_type_hint(Gdk.WindowTypeHint.NORMAL); self.set_keep_below(True); self.stick(); self.set_app_paintable(True)
        scr = self.get_screen(); vis = scr.get_rgba_visual()
        if vis: self.set_visual(vis)
        self.area = Gtk.DrawingArea(); self.add(self.area)
        self.area.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        self.area.connect("draw", self.on_draw); self.area.connect("button-press-event", self.on_press)
        self.area.connect("button-release-event", self.on_release); self.area.connect("motion-notify-event", self.on_motion)
        self.area.connect("leave-notify-event", lambda *a: self._hover(None))
        self.area.set_has_tooltip(True); self.area.connect("query-tooltip", self.on_tip)
        self.area.connect("drag-begin", self.on_drag_begin); self.area.connect("drag-data-get", self.on_drag_data_get); self.area.connect("drag-end", self.on_drag_end)
        self.area.drag_dest_set(Gtk.DestDefaults.ALL, [Gtk.TargetEntry.new("text/uri-list", 0, 1)], Gdk.DragAction.COPY | Gdk.DragAction.MOVE)
        self.area.connect("drag-data-received", self.on_drag_data_received)
        self.vw = load_view()
        self.geom(); self.model = dfmodel.Model(STATE); self.entries = {}; self.cur = {}
        self.hover = None; self.press = None; self.drag = None; self.sel = set(); self.band = None; self.view = None; self.pop = {}; self.tick_id = 0; self.last_click = (None, 0)
        self.refresh()
        self.mon = Gio.File.new_for_path(DESK).monitor_directory(Gio.FileMonitorFlags.NONE, None)
        self.mon.connect("changed", lambda *a: GLib.timeout_add(300, self.refresh_once)); self._rf = False
        GLib.timeout_add_seconds(4, lambda: (self.refresh(), True)[1])
        retint(); GLib.timeout_add_seconds(2, lambda: (self.area.queue_draw() if retint() else None, True)[1])
        self.connect("realize", lambda *a: self.shape()); self.connect("map-event", lambda *a: GLib.idle_add(self.shape) and False)
        self.show_all(); self.lower_window()
        self.connect("focus-in-event", lambda *a: (self.lower_window(), False)[1])

    def lower_window(self):
        w = self.get_window()
        if w: w.lower()

    def geom(self):
        d = Gdk.Display.get_default(); mon = d.get_primary_monitor() or d.get_monitor(0)
        wa = mon.get_workarea(); self.wx, self.wy, self.ww, self.wh = wa.x, wa.y, wa.width, wa.height
        self.mg = mon.get_geometry()
        self.rows = max(1, (self.wh - 2 * MY) // CH)
        self.move(self.wx, self.wy); self.set_default_size(self.ww, self.wh); self.resize(self.ww, self.wh)

    # ---- data
    def refresh_once(self):
        self.refresh(); return False
    def refresh(self):
        names = list_entries()
        for n in names:
            if n not in self.entries or not os.path.exists(self.entries[n].path): self.entries[n] = Entry(n)
        for n in list(self.entries):
            if n not in names: del self.entries[n]
        vis = [n for n in names if True]
        self.model.sync(vis, self.rows)
        if self.vw["auto"]: self.model.arrange(self.sorted_keys(), self.rows)
        self.layout_items()
        if self.view is not None: self.view.refresh()
        self.area.queue_draw(); self.shape(); return True

    def cellpos(self, c, r): return MX + c * CW + CW / 2, MY + r * CH + ICON / 2 + 12

    def layout_items(self):
        self.items = []
        if not self.vw["show"]:
            self.cur = {}; self.kick(); return
        for k in self.model.keys(list(self.entries)):
            c, r = self.model.pos[k]; x, y = self.cellpos(c, r)
            if k.startswith("f:"):
                f = self.model.folders[k[2:]]; label = self.model.title(k[2:], FA)
                icons = [icon_pb(self.entries[i].icon, 32) for i in f["items"] if i in self.entries]
            else:
                e = self.entries[k[2:]]; label = e.name; icons = [icon_pb(e.icon, ICON)]
            self.items.append({"key": k, "label": label, "icons": icons, "x": x, "y": y})
            cp = self.cur.get(k)
            if cp is None: self.cur[k] = [x, y]
        for k in list(self.cur):
            if k not in {i["key"] for i in self.items}: del self.cur[k]
        self.kick()

    def item_at(self, px, py, exclude=None):
        for it in reversed(self.items):
            if it["key"] == exclude: continue
            cx, cy = self.cur[it["key"]]
            if abs(px - cx) <= CW / 2 - 6 and cy - ICON / 2 - 8 <= py <= cy + ICON / 2 + 34: return it
        return None

    def _icon_box(self, it):
        cx, cy = self.cur[it["key"]]
        return (cx - CW / 2 + 6, cy - ICON / 2 - 8, cx + CW / 2 - 6, cy + ICON / 2 + 34)

    def center_hit(self, it, px, py):
        cx, cy = self.cur[it["key"]]
        return abs(px - cx) <= 30 and abs(py - cy) <= 30

    # ---- input region: only icons take the mouse (the rest falls through to xfdesktop)
    def shape(self):
        w = self.area.get_window() or self.get_window()
        if not w: return False
        reg = cairo.Region(cairo.RectangleInt(0, 0, self.ww, self.wh))
        for win in (self.get_window(), self.area.get_window()):
            if win: win.input_shape_combine_region(reg, 0, 0)
        return False

    # ---- animation
    def kick(self):
        if not self.tick_id: self.tick_id = GLib.timeout_add(16, self.tick)
    def tick(self):
        busy = False; now = time.time()
        for it in self.items:
            if self.drag and self.drag["key"] == it["key"]: continue
            cp = self.cur[it["key"]]
            for i, tgt in enumerate((it["x"], it["y"])):
                d = tgt - cp[i]
                if abs(d) > 0.5: cp[i] += d * 0.28; busy = True
                else: cp[i] = tgt
        for k in list(self.pop):
            if now - self.pop[k] > 0.45: del self.pop[k]
            else: busy = True
        if self.drag: busy = True
        self.area.queue_draw()
        if not busy: self.tick_id = 0; self.shape(); return False
        return True

    def popscale(self, k):
        t0 = self.pop.get(k)
        if t0 is None: return 1.0
        t = min(1, (time.time() - t0) / 0.45); return 1 + 0.18 * math.sin(t * math.pi)

    # ---- drawing
    def on_draw(self, w, cr):
        cr.set_operator(cairo.OPERATOR_SOURCE); cr.set_source_rgba(0, 0, 0, 0); cr.paint(); cr.set_operator(cairo.OPERATOR_OVER)
        tgt = self.drag_target() if self.drag else None
        for it in self.items:
            if self.drag and self.drag["key"] == it["key"]: continue
            cx, cy = self.cur[it["key"]]
            if self.drag and it["key"] in self.sel and self.drag["key"] in self.sel:  # the rest of the selection travels along
                dk = self.cur[self.drag["key"]]; cx += self.drag["x"] - dk[0]; cy += self.drag["y"] - dk[1]
            self.draw_item(cr, it, cx, cy, hot=(it["key"] == self.hover and not self.drag), glow=(tgt is not None and it["key"] == tgt["key"]))
        if self.drag:
            it = next(i for i in self.items if i["key"] == self.drag["key"])
            px, py = self.drag["x"], self.drag["y"]
            if tgt is None:  # where it would land
                c = self.drop_cell(px, py); x, y = self.cellpos(*c)
                rrect(cr, x - CW / 2 + 8, y - ICON / 2 - 6, CW - 16, ICON + 40, 14); cr.set_source_rgba(*NEON, 0.10); cr.fill_preserve(); cr.set_source_rgba(*NEON, 0.45); cr.set_line_width(1.5); cr.stroke()
            self.draw_item(cr, it, px, py, hot=False, glow=False, lift=True)
        if self.band:
            x0, y0, x1, y1 = self.band; x, y, w_, h_ = min(x0, x1), min(y0, y1), abs(x1 - x0), abs(y1 - y0)
            cr.rectangle(x, y, w_, h_); cr.set_source_rgba(*NEON, 0.18); cr.fill_preserve(); cr.set_source_rgba(*NEON, 0.85); cr.set_line_width(1.0); cr.stroke()
        return False

    def draw_item(self, cr, it, cx, cy, hot, glow, lift=False):
        if it["key"] in self.sel and not lift:
            rrect(cr, cx - CW / 2 + 6, cy - ICON / 2 - 8, CW - 12, ICON + 46, 12); cr.set_source_rgba(*NEON, 0.26); cr.fill_preserve(); cr.set_source_rgba(*NEON, 0.8); cr.set_line_width(1.2); cr.stroke()
        elif hot:
            rrect(cr, cx - CW / 2 + 6, cy - ICON / 2 - 8, CW - 12, ICON + 46, 12); cr.set_source_rgba(1, 1, 1, 0.13); cr.fill()
        sc = self.popscale(it["key"]) * (1.12 if lift else 1.0) * (1.12 if glow else 1.0)
        if it["key"].startswith("f:"): folder_tile(cr, cx, cy, ICON + 10, it["icons"], sc, 1.0 if glow else 0.0)
        else: draw_icon(cr, it["icons"][0], cx, cy, ICON, sc, 0.85 if lift else 1.0)
        if not lift: text(cr, it["label"], cx, cy + ICON / 2 + 8, CW - 10, 9.5)

    # ---- mouse
    def on_tip(self, w, x, y, kb, tip):
        if self.drag or self.press: return False
        it = self.item_at(x, y)
        if not it: return False
        k = it["key"]
        if k.startswith("f:"):
            f = self.model.folders[k[2:]]; names = [self.entries[i].name for i in f["items"] if i in self.entries]
            tip.set_text("\n".join([it["label"], tr("tip_folder"), ", ".join(names[:8]) + (" ..." if len(names) > 8 else "")])); return True
        e = self.entries.get(k[2:])
        if not e: return False
        tip.set_text(e.tip()); return True
    def _hover(self, k):
        if k != self.hover: self.hover = k; self.area.queue_draw()
    def on_motion(self, w, ev):
        if self.press and not self.drag and (abs(ev.x - self.press["x0"]) > 6 or abs(ev.y - self.press["y0"]) > 6) and self.press["key"].startswith(("a:", "f:")):
            self.drag = {"key": self.press["key"], "x": ev.x, "y": ev.y, "dx": ev.x - self.press["cx"], "dy": ev.y - self.press["cy"]}
            self.shape(); self.kick()
        if self.band:
            self.band[2], self.band[3] = ev.x, ev.y
            x0, y0, x1, y1 = self.band; l, r = sorted((x0, x1)); t, b = sorted((y0, y1))
            hit = {it["key"] for it in self.items if self._icon_box(it)[0] < r and self._icon_box(it)[2] > l and self._icon_box(it)[1] < b and self._icon_box(it)[3] > t}
            self.sel = (self.band_base | hit) if self.band_add else hit
            self.area.queue_draw()
        elif self.drag:
            self.drag["x"], self.drag["y"] = ev.x - self.drag["dx"], ev.y - self.drag["dy"]; self.area.queue_draw()
            if self.over_other_window(ev.x_root, ev.y_root) and self.start_native_drag(ev): return True
        else:
            it = self.item_at(ev.x, ev.y); self._hover(it["key"] if it else None)
        return True

    # ---- dragging files out to other windows (file manager, browser, chat) and in from them
    def over_other_window(self, rx, ry):
        """True when the pointer is over an ordinary application window instead of the bare desktop."""
        try:
            mine = {self.get_window()} | ({self.view.get_window()} if self.view is not None else set())
            for w in reversed(self.get_screen().get_window_stack() or []):
                if w in mine or not w.is_visible(): continue
                if w.get_state() & (Gdk.WindowState.ICONIFIED | Gdk.WindowState.WITHDRAWN): continue
                if w.get_type_hint() not in (Gdk.WindowTypeHint.NORMAL, Gdk.WindowTypeHint.DIALOG, Gdk.WindowTypeHint.UTILITY): continue
                r = w.get_frame_extents()
                if r.x <= rx < r.x + r.width and r.y <= ry < r.y + r.height: return True
        except Exception as e: print("window test failed", e, file=sys.stderr)
        return False

    def drag_files(self):
        d = self.drag["key"] if self.drag else None
        names = [x[2:] for x in sorted(self.sel) if x.startswith("a:") and x[2:] in self.entries]
        if d and d.startswith("a:") and d[2:] not in names: names = [d[2:]]
        return names

    def start_native_drag(self, ev):
        names = self.drag_files()
        if not names: return False
        self._dnd_uris = [Gio.File.new_for_path(os.path.join(DESK, n)).get_uri() for n in names]
        self._dnd_icon = icon_pb(self.entries[names[0]].icon, 48)
        self.drag = None; self.press = None; self.shape(); self.area.queue_draw()
        tl = Gtk.TargetList.new([Gtk.TargetEntry.new("text/uri-list", 0, 1), Gtk.TargetEntry.new("text/plain", 0, 2)])
        self.area.drag_begin_with_coordinates(tl, Gdk.DragAction.COPY | Gdk.DragAction.MOVE | Gdk.DragAction.LINK, 1, ev, -1, -1)
        return True

    def on_drag_begin(self, w, ctx):
        if getattr(self, "_dnd_icon", None) is not None: Gtk.drag_set_icon_pixbuf(ctx, self._dnd_icon, 24, 24)

    def on_drag_data_get(self, w, ctx, sel, info, t):
        uris = getattr(self, "_dnd_uris", [])
        if info == 1: sel.set_uris(uris)
        else: sel.set_text("\n".join(Gio.File.new_for_uri(u).get_path() or u for u in uris), -1)

    def on_drag_end(self, w, ctx):
        self._dnd_uris = []; GLib.timeout_add(300, self.refresh_once)

    def on_drag_data_received(self, w, ctx, x, y, sel, info, t):
        """Files dropped on the desktop from a file manager."""
        ok = False; move = ctx.get_selected_action() == Gdk.DragAction.MOVE
        try:
            made = []
            for u in sel.get_uris() or []:
                src = Gio.File.new_for_uri(u).get_path()
                if not src or not os.path.exists(src): continue
                if os.path.dirname(os.path.abspath(src)) == os.path.abspath(DESK): made.append(os.path.basename(src)); ok = True; continue
                made.append(self.put_in_desktop(src, move)); ok = True
            self.refresh()
            c = self.drop_cell(x, y)
            for i, n in enumerate(made):
                if "a:" + n in self.model.pos: self.model.move("a:" + n, (c[0], min(c[1] + i, self.rows - 1)), self.rows)
            self.refresh()
        except Exception as e: print("drop failed", e, file=sys.stderr)
        Gtk.drag_finish(ctx, ok, ok and move, t)

    def put_in_desktop(self, src, move):
        import shutil
        dst = os.path.join(DESK, unique_name(DESK, os.path.basename(src)))
        if move: shutil.move(src, dst)
        elif os.path.isdir(src): shutil.copytree(src, dst, symlinks=True)
        else: shutil.copy2(src, dst)
        return os.path.basename(dst)

    # ---- clipboard (the same format Thunar uses, so copy here and paste there works and the other way round)
    def clip_set(self, names, cut):
        paths = [os.path.join(DESK, n) for n in names]
        uris = [Gio.File.new_for_path(p).get_uri() for p in paths]
        data = (("cut" if cut else "copy") + "\n" + "\n".join(uris)).encode()
        tg = [Gtk.TargetEntry.new("x-special/gnome-copied-files", 0, 0), Gtk.TargetEntry.new("text/uri-list", 0, 1)]
        def get(cb, sel, info, _d):
            if info == 0: sel.set(Gdk.Atom.intern("x-special/gnome-copied-files", False), 8, data)
            else: sel.set_uris(uris)
        self._clip = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD); self._clip.set_with_data(tg, get, lambda *a: None, None)

    def paste(self):
        cb = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        def got(c, sel, _d):
            cut = False; uris = []
            raw = sel.get_data() if sel is not None else None
            if raw:
                lines = raw.decode("utf-8", "replace").split("\n"); cut = lines[0].strip() == "cut"; uris = [l.strip() for l in lines[1:] if l.strip()]
            else: uris = list(sel.get_uris() or []) if sel is not None else []
            if not uris:
                c.request_uris(lambda c2, u, _x: self._paste_uris(list(u or []), False), None); return
            self._paste_uris(uris, cut)
        cb.request_contents(Gdk.Atom.intern("x-special/gnome-copied-files", False), got, None)

    def _paste_uris(self, uris, cut):
        for u in uris:
            try:
                src = Gio.File.new_for_uri(u).get_path()
                if src and os.path.exists(src): self.put_in_desktop(src, cut)
            except Exception as e: print("paste failed", u, e, file=sys.stderr)
        GLib.timeout_add(200, self.refresh_once)

    def clip_has(self):
        try: return Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).wait_is_target_available(Gdk.Atom.intern("x-special/gnome-copied-files", False)) or Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).wait_is_uris_available()
        except Exception: return True

    def drag_target(self):
        d = self.drag
        if not d: return None
        it = self.item_at(d["x"], d["y"], exclude=d["key"])
        if it and self.center_hit(it, d["x"], d["y"]) and d["key"].startswith("a:"): return it
        return None

    def drop_cell(self, px, py):
        c = int(round((px - MX - CW / 2) / CW)); r = int(round((py - MY - ICON / 2 - 12) / CH))
        c = max(0, min(c, (self.ww - 2 * MX) // CW - 1)); r = max(0, min(r, self.rows - 1))
        return (c, r)

    def on_press(self, w, ev):
        it = self.item_at(ev.x, ev.y)
        add = bool(ev.state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.SHIFT_MASK))
        if not it or ev.button == 1:
            # a click on the desktop takes the keyboard focus, so an open Start menu / popup (which closes when it loses focus) goes away
            try:
                self.set_accept_focus(True); self.get_window().focus(ev.time)
            except Exception: pass
        if not it:
            if ev.button == 1:  # empty desktop: start the selection rectangle
                self.band_add = add; self.band_base = set(self.sel) if add else set()
                if not add: self.sel = set()
                self.band = [ev.x, ev.y, ev.x, ev.y]; self.area.queue_draw()
            elif ev.button == 3:
                self.sel = set(); self.area.queue_draw(); self.desktop_menu(ev)
            return True
        if ev.button == 3:
            if it["key"] not in self.sel: self.sel = {it["key"]}
            self.area.queue_draw(); self.menu(it, ev); return True
        if ev.button != 1: return True
        if add:
            self.sel ^= {it["key"]}; self.area.queue_draw(); return True
        if it["key"] not in self.sel: self.sel = {it["key"]}; self.area.queue_draw()
        cx, cy = self.cur[it["key"]]
        self.press = {"key": it["key"], "x0": ev.x, "y0": ev.y, "cx": cx, "cy": cy}
        return True

    def on_release(self, w, ev):
        p, d = self.press, self.drag; self.press = None
        if self.band:
            self.band = None; self.area.queue_draw(); return True
        if d:
            self.drag = None; tgt = None
            it = self.item_at(d["x"], d["y"], exclude=d["key"])
            if it and self.center_hit(it, d["x"], d["y"]) and d["key"].startswith("a:"): tgt = it
            if tgt:
                nk = self.model.drop_on(d["key"], tgt["key"], self.rows)
                self.refresh(); 
                if nk: self.pop[nk] = time.time()
            else:
                ok = self.model.pos.get(d["key"], [0, 0]); nc = self.drop_cell(d["x"], d["y"])
                dc, dr = nc[0] - ok[0], nc[1] - ok[1]
                group = [k for k in self.sel if k != d["key"] and k in self.model.pos] if d["key"] in self.sel else []
                self.model.move(d["key"], nc, self.rows)
                for k in group:
                    c0 = self.model.pos[k]; self.model.move(k, (c0[0] + dc, c0[1] + dr), self.rows)
                self.refresh()
            self.shape(); self.kick(); return True
        if p and ev.button == 1:
            k = p["key"]
            if len(self.sel) > 1: self.sel = {k}; self.area.queue_draw()
            if k.startswith("f:"): self.open_folder(k[2:])
            else:
                now = time.time(); lk, lt = self.last_click
                if lk == k and now - lt < 0.5:
                    self.entries[k[2:]].launch(); self.last_click = (None, 0)
                else: self.last_click = (k, now)
        return True

    def menu(self, it, ev):
        m = Gtk.Menu(); k = it["key"]
        def add(label, cb, enabled=True):
            mi = Gtk.MenuItem(label=label); mi.connect("activate", lambda *a: cb()); mi.set_sensitive(enabled); m.append(mi)
        def sep(): m.append(Gtk.SeparatorMenuItem())
        names = sorted(x[2:] for x in self.sel if x.startswith("a:") and x[2:] in self.entries)
        if k.startswith("f:") and len(self.sel) <= 1:
            fid = k[2:]
            add(tr("open"), lambda: self.open_folder(fid)); add(tr("rename"), lambda: self.rename(fid))
            add(tr("ungroup"), lambda: (self.model.ungroup(fid, self.rows), self.refresh()))
        else:
            if not names: names = [k[2:]]
            one = len(names) == 1
            add(tr("open") if one else tr("open_sel").format(len(names)), lambda: [self.entries[n].launch() for n in names])
            sep()
            add(tr("cut"), lambda: self.clip_set(names, True)); add(tr("copy"), lambda: self.clip_set(names, False))
            sep()
            if one and not names[0].endswith(".desktop"): add(tr("open_with"), lambda: self.open_with(names[0]))
            if one and not names[0].endswith(".desktop"): add(tr("link"), lambda: self.make_link(names[0]))
            if one and not names[0].endswith(".desktop"): add(tr("rename_file"), lambda: self.rename_file(names[0]))
            add(tr("trash") if one else tr("trash_sel").format(len(names)), lambda: [self.trash(n) for n in names])
            sep()
            if one: add(tr("copy_path"), lambda: Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(os.path.join(DESK, names[0]), -1))
            add(tr("show_fm"), lambda: subprocess.Popen(["xdg-open", DESK], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
            if one: sep(); add(tr("props"), lambda: self.properties(names[0]))
        m.show_all(); m.popup_at_pointer(ev)

    def desktop_menu(self, ev):
        m = Gtk.Menu()
        def add(label, cb, enabled=True):
            mi = Gtk.MenuItem(label=label); mi.connect("activate", lambda *a: cb()); mi.set_sensitive(enabled); m.append(mi)
        def sep(): m.append(Gtk.SeparatorMenuItem())
        def run(cmd): return lambda: subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=DESK if os.path.isdir(DESK) else None)
        def sub(label, items):
            mi = Gtk.MenuItem(label=label); sm = Gtk.Menu(); mi.set_submenu(sm); m.append(mi)
            for lab, cb, kind, on in items:
                if kind == "check": x = Gtk.CheckMenuItem(label=lab); x.set_active(on)
                elif kind == "radio": x = Gtk.CheckMenuItem(label=lab); x.set_active(on); x.set_draw_as_radio(True)
                else: x = Gtk.MenuItem(label=lab)
                x.connect("activate", lambda w, cb=cb, kind=kind: cb() if kind == "item" or w.get_active() or kind == "check" else None); sm.append(x)
        v = self.vw
        sub(tr("view"), [(tr("show_icons"), lambda: self.set_view(show=not v["show"]), "check", v["show"]),
                         (tr("size_l"), lambda: self.set_view(size="large"), "radio", v["size"] == "large"),
                         (tr("size_m"), lambda: self.set_view(size="medium"), "radio", v["size"] == "medium"),
                         (tr("size_s"), lambda: self.set_view(size="small"), "radio", v["size"] == "small"),
                         (tr("auto"), lambda: self.set_view(auto=not v["auto"]), "check", v["auto"])])
        sub(tr("sort"), [(tr("s_name"), lambda: self.sort_by("name"), "item", False), (tr("s_type"), lambda: self.sort_by("type"), "item", False),
                         (tr("s_date"), lambda: self.sort_by("date"), "item", False), (tr("s_size"), lambda: self.sort_by("size"), "item", False)])
        add(tr("refresh"), self.refresh)
        sep()
        sub(tr("new"), [(tr("new_folder"), lambda: self.create_new(True), "item", False), (tr("new_file"), lambda: self.create_new(False), "item", False)])
        add(tr("paste"), self.paste, self.clip_has())
        sep()
        add(tr("term"), run(["xfce4-terminal", "--working-directory=" + DESK])); add(tr("show_fm"), run(["xdg-open", DESK]))
        sep()
        add(tr("display"), run(["xfce4-display-settings"])); add(tr("personalize"), run(["lmg-customize"])); add(tr("settings"), run(["lmg-settings"]))
        m.show_all(); m.popup_at_pointer(ev)

    # ---- view options (like Windows: View, Sort by, Auto arrange)
    def set_view(self, **kw):
        self.vw.update(kw); save_view(self.vw)
        if "size" in kw:
            apply_size(self.vw["size"]); self.geom()
            self.model.arrange(self.sorted_keys(by_cell=True), self.rows)       # the grid changed: re-flow in the same order
            self.cur = {}
        self.refresh(); self.area.queue_draw()

    def sorted_keys(self, by_cell=False):
        keys = self.model.keys(list(self.entries))
        if by_cell: return sorted(keys, key=lambda k: tuple(self.model.pos.get(k, (999, 999))))
        how = self.vw.get("sort", "name")
        def info(k):
            if k.startswith("f:"): return (0, "", 0, 0)
            e = self.entries[k[2:]]
            try: st = os.stat(e.path)
            except OSError: return (1, "", 0, 0)
            return (1, os.path.splitext(e.file)[1].lower(), -st.st_mtime, st.st_size)
        if how == "type": key = lambda k: (info(k)[0], info(k)[1], self.label(k).lower())
        elif how == "date": key = lambda k: (info(k)[0], info(k)[2])
        elif how == "size": key = lambda k: (info(k)[0], -info(k)[3])
        else: key = lambda k: (info(k)[0], self.label(k).lower())
        return sorted(keys, key=key)

    def label(self, k):
        return self.model.title(k[2:], FA) if k.startswith("f:") else self.entries[k[2:]].name

    def sort_by(self, how):
        self.vw["sort"] = how; save_view(self.vw)
        self.model.arrange(self.sorted_keys(), self.rows); self.cur = {}; self.refresh(); self.area.queue_draw()

    def properties(self, fname):
        e = self.entries.get(fname); p = os.path.join(DESK, fname)
        import datetime, stat as _st
        dlg = Gtk.Dialog(title=tr("props") + " - " + (e.name if e else fname), flags=Gtk.DialogFlags.MODAL); dlg.set_keep_above(True)
        g = Gtk.Grid(column_spacing=14, row_spacing=8, margin=18)
        rows = []
        try:
            st = os.stat(p)
            if fname.endswith(".desktop") and e:
                rows += [(tr("p_name"), e.name), (tr("p_type"), tr("p_prog")), (tr("p_cmd"), getattr(e, "exec", "") or "")]
            else:
                info = Gio.File.new_for_path(p).query_info("standard::content-type,standard::display-name", 0, None)
                rows += [(tr("p_name"), info.get_display_name()), (tr("p_type"), Gio.content_type_get_description(info.get_content_type() or "") or "")]
            rows.append((tr("p_where"), DESK))
            if os.path.isdir(p):
                try: rows.append((tr("p_size"), "%d %s" % (len(os.listdir(p)), tr("p_items"))))
                except OSError: pass
            else: rows.append((tr("p_size"), "%s (%d B)" % (GLib.format_size(st.st_size), st.st_size)))
            f = lambda t: datetime.datetime.fromtimestamp(t).strftime("%Y-%m-%d %H:%M")
            rows += [(tr("p_mod"), f(st.st_mtime)), (tr("p_acc"), f(st.st_atime)), (tr("p_perm"), _st.filemode(st.st_mode))]
        except OSError as x: rows = [(tr("p_name"), fname), ("", str(x))]
        for i, (k, v) in enumerate(rows):
            a = Gtk.Label(label=k, xalign=1); a.get_style_context().add_class("dim-label"); b = Gtk.Label(label=v, xalign=0, selectable=True, wrap=True, max_width_chars=48)
            g.attach(a, 0, i, 1, 1); g.attach(b, 1, i, 1, 1)
        dlg.get_content_area().add(g); dlg.add_button(tr("p_close"), Gtk.ResponseType.CLOSE); dlg.show_all(); dlg.run(); dlg.destroy()

    def open_with(self, fname):
        try:
            d = Gtk.AppChooserDialog.new_for_content_type(None, Gtk.DialogFlags.MODAL, Gio.content_type_guess(fname, None)[0]); d.set_keep_above(True)
            if d.run() == Gtk.ResponseType.OK:
                ai = d.get_app_info()
                if ai: ai.launch([Gio.File.new_for_path(os.path.join(DESK, fname))], launch_ctx())
            d.destroy()
        except Exception as x: print("open with failed", x, file=sys.stderr)

    def make_link(self, fname):
        try:
            n = unique_name(DESK, fname + " - link"); os.symlink(os.path.join(DESK, fname), os.path.join(DESK, n)); self.refresh()
        except OSError as x: print("link failed", x, file=sys.stderr)

    def create_new(self, folder):
        try:
            os.makedirs(DESK, exist_ok=True)
            n = unique_name(DESK, tr("new_name") if folder else tr("new_fname"))
            if folder: os.mkdir(os.path.join(DESK, n))
            else: open(os.path.join(DESK, n), "a").close()
            self.refresh()
            if n in self.entries: self.sel = {"a:" + n}; self.rename_file(n)
        except Exception as e: print("create failed", e, file=sys.stderr)

    def rename_file(self, fname):
        dlg = Gtk.Dialog(title=tr("rename_file"), flags=Gtk.DialogFlags.MODAL); dlg.set_keep_above(True)
        e = Gtk.Entry(); e.set_text(fname); e.set_activates_default(True); e.set_width_chars(34)
        dlg.get_content_area().add(e); dlg.add_button(tr("cancel"), Gtk.ResponseType.CANCEL); dlg.add_button(tr("ok"), Gtk.ResponseType.OK)
        dlg.set_default_response(Gtk.ResponseType.OK); dlg.show_all()
        base = os.path.splitext(fname)[0]; e.select_region(0, len(base))
        if dlg.run() == Gtk.ResponseType.OK:
            new = e.get_text().strip().replace("/", "")
            if new and new != fname and not os.path.exists(os.path.join(DESK, new)):
                try: os.rename(os.path.join(DESK, fname), os.path.join(DESK, new))
                except OSError as x: print("rename failed", x, file=sys.stderr)
            self.refresh()
        dlg.destroy()

    def trash(self, fname):
        try: Gio.File.new_for_path(os.path.join(DESK, fname)).trash(None)
        except Exception as e: print("trash failed", e, file=sys.stderr)
        GLib.timeout_add(200, self.refresh_once)

    def rename(self, fid):
        dlg = Gtk.Dialog(title=tr("name"), flags=Gtk.DialogFlags.MODAL); dlg.set_keep_above(True)
        e = Gtk.Entry(); e.set_text(self.model.title(fid, FA)); e.set_activates_default(True)
        dlg.get_content_area().add(e); dlg.add_button(tr("cancel"), Gtk.ResponseType.CANCEL); b = dlg.add_button(tr("ok"), Gtk.ResponseType.OK)
        dlg.set_default_response(Gtk.ResponseType.OK); dlg.show_all()
        if dlg.run() == Gtk.ResponseType.OK: self.model.rename(fid, e.get_text()); self.refresh()
        dlg.destroy()

    # ---- the open folder
    def open_folder(self, fid):
        if self.view is not None: return
        k = "f:" + fid; cx, cy = self.cur.get(k, (self.ww / 2, self.wh / 2))
        self.view = FolderView(self, fid, (self.wx + cx, self.wy + cy)); self.shape()

    def folder_closed(self):
        self.view = None; self.shape(); self.area.queue_draw()

class FolderView(Gtk.Window):
    """Full-screen glass overlay with the folder panel in the middle."""
    PC, PCW, PCH = 4, 124, 128
    def __init__(self, layer, fid, origin):
        super().__init__(type=Gtk.WindowType.TOPLEVEL, title="LMG Folder")
        self.layer, self.fid, self.origin = layer, fid, origin
        self.set_decorated(False); self.set_skip_taskbar_hint(True); self.set_keep_above(True); self.set_app_paintable(True)
        vis = self.get_screen().get_rgba_visual()
        if vis: self.set_visual(vis)
        self.area = Gtk.DrawingArea(); self.add(self.area)
        self.area.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.SCROLL_MASK | Gdk.EventMask.SMOOTH_SCROLL_MASK)
        self.area.connect("draw", self.on_draw); self.area.connect("button-press-event", self.on_press)
        self.area.connect("button-release-event", self.on_release); self.area.connect("motion-notify-event", self.on_motion)
        self.area.connect("scroll-event", self.on_scroll); self.connect("key-press-event", self.on_key)
        self.area.set_has_tooltip(True); self.area.connect("query-tooltip", self.on_tip)
        g = layer.mg; self.set_default_size(g.width, g.height); self.move(g.x, g.y); self.sw, self.sh = g.width, g.height; self.gx, self.gy = g.x, g.y
        self.scroll = 0.0; self.sv = 0.0; self.hover = None; self.press = None; self.drag = None; self.bar_drag = None
        self.t0 = time.time(); self.closing = None; self.refresh()
        self.fullscreen(); self.show_all(); self.present_with_time(Gtk.get_current_event_time())
        GLib.timeout_add(16, self.tick)

    def refresh(self):
        L = self.layer; f = L.model.folders.get(self.fid)
        if f is None: self.begin_close(); return
        self.title = L.model.title(self.fid, FA)
        self.its = [(n, L.entries[n]) for n in f["items"] if n in L.entries]
        rows = max(1, math.ceil(len(self.its) / self.PC)); self.rows_total = rows
        self.pw = self.PC * self.PCW + 60; self.vis_rows = min(rows, 3)
        self.ph = 84 + self.vis_rows * self.PCH + 24
        self.px = (self.sw - self.pw) / 2; self.py = (self.sh - self.ph) / 2 - 10
        self.max_scroll = max(0, rows * self.PCH - self.vis_rows * self.PCH)
        self.scroll = min(self.scroll, self.max_scroll); self.sv = self.scroll

    def ph_progress(self):
        now = time.time()
        if self.closing is not None: return max(0.0, 1 - (now - self.closing) / 0.22)
        return min(1.0, (now - self.t0) / 0.32)
    def tick(self):
        if self.closing is not None and time.time() - self.closing > 0.23:
            self.layer.folder_closed(); self.destroy(); return False
        self.sv += (self.scroll - self.sv) * 0.3
        self.area.queue_draw(); return True

    def begin_close(self):
        if self.closing is None: self.closing = time.time()

    def item_rect(self, i):
        r, c = divmod(i, self.PC)
        x = self.px + 30 + c * self.PCW; y = self.py + 84 + r * self.PCH - self.sv
        return x, y, self.PCW, self.PCH
    def item_at(self, mx, my):
        if not (self.px < mx < self.px + self.pw and self.py + 84 <= my < self.py + 84 + self.vis_rows * self.PCH): return None
        for i, (n, e) in enumerate(self.its):
            x, y, w, h = self.item_rect(i)
            if x <= mx <= x + w and y <= my <= y + h: return i
        return None

    def on_draw(self, w, cr):
        p = self.ph_progress(); closing = self.closing is not None
        cr.set_operator(cairo.OPERATOR_SOURCE); cr.set_source_rgba(0, 0, 0, 0); cr.paint(); cr.set_operator(cairo.OPERATOR_OVER)
        cr.set_source_rgba(0.02, 0.05, 0.12, 0.42 * (ease_out(p))); cr.paint()
        s = ease_out(p) if closing else ease_out_back(p); s = max(0.05, s)
        ox, oy = self.origin[0] - self.gx, self.origin[1] - self.gy; tx, ty = self.sw / 2, self.py + self.ph / 2
        k = ease_out(p); cx = ox + (tx - ox) * k; cy = oy + (ty - oy) * k
        cr.save(); cr.translate(cx, cy); cr.scale(s, s); cr.translate(-self.sw / 2, -(self.py + self.ph / 2))
        cr.push_group()
        px, py, pw, ph = self.px, self.py, self.pw, self.ph
        for i, a in ((16, .04), (11, .06), (7, .09), (4, .13)):  # neon glow
            rrect(cr, px - i, py - i, pw + 2 * i, ph + 2 * i, 30 + i); cr.set_source_rgba(*NEON, a); cr.fill()
        rrect(cr, px, py, pw, ph, 30); cr.set_source_rgba(0.06, 0.11, 0.2, 0.62); cr.fill_preserve()
        cr.set_source_rgba(*NEON, 1.0); cr.set_line_width(2.5); cr.stroke()
        text(cr, self.title, self.sw / 2, py + 22, pw - 120, 15, (1, 1, 1, 1), 1)
        cr.save(); cr.rectangle(px + 10, py + 80, pw - 20, self.vis_rows * self.PCH + 6); cr.clip()
        for i, (n, e) in enumerate(self.its):
            x, y, w_, h = self.item_rect(i)
            if y + h < py + 80 or y > py + ph: continue
            if i == self.hover and not self.drag:
                rrect(cr, x + 6, y + 4, w_ - 12, h - 8, 14); cr.set_source_rgba(1, 1, 1, 0.14); cr.fill()
            if self.drag and self.drag["i"] == i: continue
            draw_icon(cr, icon_pb(e.icon, 64), x + w_ / 2, y + 44, 56)
            text(cr, e.name, x + w_ / 2, y + 80, w_ - 14, 10, (1, 1, 1, 1), 2)
        cr.restore()
        if self.max_scroll > 0:  # scroll bar on the edge
            th = self.vis_rows * self.PCH; bh = max(30, th * th / (th + self.max_scroll)); by = py + 84 + (th - bh) * (self.sv / self.max_scroll)
            rrect(cr, px + pw - 16, py + 84, 6, th, 3); cr.set_source_rgba(1, 1, 1, 0.12); cr.fill()
            rrect(cr, px + pw - 16, by, 6, bh, 3); cr.set_source_rgba(*NEON, 0.95); cr.fill()
        cr.pop_group_to_source(); cr.paint_with_alpha(min(1.0, p * 1.6)); cr.restore()
        if self.drag and self.py + 84 <= self.drag["y"] <= self.py + 84 + self.vis_rows * self.PCH and self.px <= self.drag["x"] <= self.px + self.pw:
            x, y, w_, h = self.item_rect(self.slot_at(self.drag["x"], self.drag["y"]))
            rrect(cr, x + 6, y + 4, w_ - 12, h - 8, 14); cr.set_source_rgba(*NEON, 0.28); cr.fill_preserve(); cr.set_source_rgba(*NEON, 0.9); cr.set_line_width(2); cr.stroke()
        if self.drag:
            e = self.its[self.drag["i"]][1]; draw_icon(cr, icon_pb(e.icon, 64), self.drag["x"], self.drag["y"], 60, 1.0, 0.9)
        return False

    def on_motion(self, w, ev):
        if self.bar_drag is not None:
            th = self.vis_rows * self.PCH; self.scroll = max(0, min(self.max_scroll, self.bar_drag[1] + (ev.y - self.bar_drag[0]) * (th + self.max_scroll) / th)); return True
        if self.press is not None and not self.drag and (abs(ev.x - self.press[1]) > 8 or abs(ev.y - self.press[2]) > 8):
            self.drag = {"i": self.press[0], "x": ev.x, "y": ev.y}
        if self.drag: self.drag["x"], self.drag["y"] = ev.x, ev.y
        else: self.hover = self.item_at(ev.x, ev.y)
        return True

    def on_tip(self, w, x, y, kb, tip):
        i = self.item_at(x, y)
        if i is None or self.drag: return False
        tip.set_text(self.its[i][1].tip()); return True

    def slot_at(self, mx, my):
        """The grid slot a point falls in (also an empty one after the last app): where a dragged app is dropped."""
        c = int((mx - self.px - 30) // self.PCW); r = int((my - self.py - 84 + self.sv) // self.PCH)
        c = max(0, min(self.PC - 1, c)); r = max(0, r)
        return max(0, min(len(self.its) - 1, r * self.PC + c))

    def item_menu(self, i, ev):
        n, e = self.its[i]; L = self.layer; m = Gtk.Menu()
        def add(label, cb):
            mi = Gtk.MenuItem(label=label); mi.connect("activate", lambda *a: cb()); m.append(mi)
        add(tr("open"), lambda: (e.launch(), self.begin_close()))
        m.append(Gtk.SeparatorMenuItem())
        add(tr("out"), lambda: (L.model.take_out(n, (0, 0), L.rows), L.refresh(), self.refresh()))
        if not n.endswith(".desktop"): add(tr("rename_file"), lambda: (L.rename_file(n), self.refresh()))
        add(tr("trash"), lambda: (L.trash(n), GLib.timeout_add(400, lambda: (self.refresh(), False)[1])))
        m.append(Gtk.SeparatorMenuItem())
        add(tr("copy_path"), lambda: Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(os.path.join(DESK, n), -1))
        add(tr("props"), lambda: L.properties(n))
        m.show_all(); m.popup_at_pointer(ev)

    def on_press(self, w, ev):
        if self.closing is not None: return True
        if ev.button == 3:
            i = self.item_at(ev.x, ev.y)
            if i is not None: self.item_menu(i, ev)
            return True
        if ev.button != 1: return True
        if self.max_scroll > 0 and self.px + self.pw - 22 <= ev.x <= self.px + self.pw - 6 and self.py + 84 <= ev.y <= self.py + 84 + self.vis_rows * self.PCH:
            self.bar_drag = (ev.y, self.scroll); return True
        if self.py <= ev.y <= self.py + 56 and self.px + 80 < ev.x < self.px + self.pw - 80:
            self.layer.rename(self.fid); self.refresh(); return True
        i = self.item_at(ev.x, ev.y)
        if i is not None: self.press = (i, ev.x, ev.y)
        elif not (self.px <= ev.x <= self.px + self.pw and self.py <= ev.y <= self.py + self.ph): self.begin_close()
        return True

    def on_release(self, w, ev):
        self.bar_drag = None; p, d = self.press, self.drag; self.press = None; self.drag = None
        if d is not None:
            if not (self.px <= ev.x <= self.px + self.pw and self.py <= ev.y <= self.py + self.ph):  # dropped outside: onto the desktop
                fname = self.its[d["i"]][0]; L = self.layer
                c = L.drop_cell(ev.x + self.gx - L.wx, ev.y + self.gy - L.wy)
                L.model.take_out(fname, c, L.rows)
                L.refresh(); self.begin_close()
            elif self.py + 84 <= ev.y <= self.py + 84 + self.vis_rows * self.PCH:                    # dropped inside the folder: change its place
                to = self.slot_at(ev.x, ev.y)
                if to != d["i"]:
                    self.layer.model.reorder(self.fid, self.its[d["i"]][0], to); self.refresh()
            return True
        if p is not None:
            i = self.item_at(ev.x, ev.y)
            if i == p[0]:
                self.its[i][1].launch(); self.begin_close()
        return True

    def on_scroll(self, w, ev):
        if ev.direction == Gdk.ScrollDirection.UP: d = -self.PCH * 0.6
        elif ev.direction == Gdk.ScrollDirection.DOWN: d = self.PCH * 0.6
        elif ev.direction == Gdk.ScrollDirection.SMOOTH: d = ev.delta_y * self.PCH * 0.5
        else: return True
        self.scroll = max(0, min(self.max_scroll, self.scroll + d)); return True

    def on_key(self, w, ev):
        k = ev.keyval
        if k == Gdk.KEY_Escape: self.begin_close()
        elif k in (Gdk.KEY_Down, Gdk.KEY_Page_Down): self.scroll = min(self.max_scroll, self.scroll + self.PCH)
        elif k in (Gdk.KEY_Up, Gdk.KEY_Page_Up): self.scroll = max(0, self.scroll - self.PCH)
        return True

def main():
    scr = Gdk.Screen.get_default()
    for _ in range(40):  # no compositor = a transparent window would be black: wait for it, else step aside
        if scr.is_composited() and scr.get_rgba_visual(): break
        time.sleep(0.5)
    else:
        print("no compositor - leaving the icons to xfdesktop", file=sys.stderr); sys.exit(3)
    L = Layer()
    L.connect("destroy", Gtk.main_quit)
    host = None
    try:   # one process for both the icons and the sidebar saves ~25 MB of RAM
        import sidebar as _sb
        if _sb.take_lock():
            _s = load_settings(); init_i18n(_s); load_css(); host = _sb.Sidebar()
    except Exception as e:
        print("lmg: sidebar not hosted here:", e, file=sys.stderr)
    lost = [0]
    def watch():  # compositor went away for good (not just restarted by Customize/session-apply, which takes a few seconds): a transparent window would turn black - step aside, the launcher brings xfdesktop's icons back
        lost[0] = 0 if scr.is_composited() else lost[0] + 1
        if lost[0] >= 8:
            print("compositor lost - leaving the icons to xfdesktop", file=sys.stderr); L.hide()
            if host is not None:   # the sidebar lived in this process: start it on its own again
                import subprocess; subprocess.Popen(["lmg-sidebar"], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            os._exit(3)
        return True
    GLib.timeout_add_seconds(2, watch)
    import lowmem; lowmem.start()
    Gtk.main()

if __name__ == "__main__":
    main()
