"""Minesword Office window: animated start screen -> one app's project page (new + recent) -> opening, plus the first-run page that downloads the engine."""
import math, os, subprocess, sys, threading
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, "/usr/lib/lmg"); sys.path.insert(0, HERE)
import gi
gi.require_version("Gtk", "3.0"); gi.require_version("Gdk", "3.0"); gi.require_version("PangoCairo", "1.0")
from gi.repository import Gtk, Gdk, GLib, GdkPixbuf, Pango, PangoCairo
import cairo
import office_core as O

LANGF = os.path.expanduser("~/.config/lmg/office/lang")
def _lang():
    try: v = open(LANGF).read().strip()
    except OSError: v = ""
    if v in ("en", "fa"): return v
    try:
        from lmgcommon import current_language; return "fa" if current_language() == "fa" else "en"
    except Exception: return "fa" if os.environ.get("LANG", "").startswith("fa") else "en"
FA = _lang() == "fa"
if FA: Gtk.Widget.set_default_direction(Gtk.TextDirection.RTL)

def L(en, fa): return fa if FA else en
def num(x):
    s = str(x); return s.translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")) if FA else s
def nm(a): return a["fa"] if FA else a["en"]
def desc(a): return a["d_fa"] if FA else a["d_en"]
def like(a): return L("Like %s" % a["like"], "مثل %s" % a["like_fa"])

try:
    from lmgcommon import admin_cmd, stream_cmd
except Exception:
    def admin_cmd(*a): return ["pkexec", "/usr/lib/lmg/bin/lmg-helper"] + list(a)
    def stream_cmd(cmd, on_line, on_done):
        def work():
            try:
                p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
                for l in p.stdout: GLib.idle_add(on_line, l.rstrip("\n"))
                p.wait(); GLib.idle_add(on_done, p.returncode)
            except Exception: GLib.idle_add(on_done, 1)
        threading.Thread(target=work, daemon=True).start()

ICONDIR = os.path.normpath(os.path.join(HERE, "../../../share/icons/hicolor/scalable/apps"))
_PIX = {}
def pix(name, size):
    """The icon as a pixbuf. Loaded from the file when the icon cache of an upgraded system does not know it yet."""
    k = (name, size)
    if k not in _PIX:
        p = None
        for path in (os.path.join(ICONDIR, name + ".svg"), "/usr/share/icons/hicolor/scalable/apps/%s.svg" % name):
            try: p = GdkPixbuf.Pixbuf.new_from_file_at_size(path, size, size); break
            except Exception: pass
        _PIX[k] = p
    return _PIX[k]
def image(name, size):
    p = pix(name, size); return Gtk.Image.new_from_pixbuf(p) if p else Gtk.Image.new_from_icon_name(name, Gtk.IconSize.DIALOG)

def ease(t): return 1 - (1 - t) ** 3
def tween(widget, ms, step, done=None):
    """Runs step(eased 0..1) on every frame for ms milliseconds."""
    st = {"t0": None}
    def tick(w, clock):
        now = clock.get_frame_time() / 1000
        if st["t0"] is None: st["t0"] = now
        t = min(1.0, (now - st["t0"]) / ms); step(ease(t))
        if t >= 1:
            if done: done()
            return False
        return True
    widget.add_tick_callback(tick)

def hexrgb(h): return tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))

CSS = """
window.mo { background-color: #0a0f1c; }
.mo label { color: #e8eef9; }
.mo .sub { color: #8ea2c0; }
.mo .dim { color: #62779a; font-size: 11px; }
.mo .title { font-size: 34px; font-weight: 800; }
.mo .h2 { font-size: 18px; font-weight: 700; }
.mo .ask { font-size: 17px; color: #b6c5dd; }
.mo .tile { background-image: none; background-color: #111a2e; border: 1px solid #1d2a47; border-radius: 20px; padding: 20px 12px 16px 12px; box-shadow: 0 6px 18px rgba(0,0,0,.35); transition: all 220ms ease; }
.mo .tile:hover { background-color: #172544; border-color: #4d86f7; box-shadow: 0 12px 30px rgba(37,99,235,.35); }
.mo .tile:active { background-color: #1c2e56; }
.mo .tname { font-size: 16px; font-weight: 700; }
.mo .card { background-color: #111a2e; border: 1px solid #1d2a47; border-radius: 18px; padding: 18px; }
.mo .row { background-image: none; background-color: #111a2e; border: 1px solid #1d2a47; border-radius: 14px; padding: 10px 14px; box-shadow: none; transition: all 200ms ease; }
.mo .row:hover { background-color: #172544; border-color: #4d86f7; }
.mo .badge { background-color: #1d2a47; border-radius: 8px; padding: 2px 8px; font-size: 10px; color: #9fb4d6; }
.mo .primary { background-image: linear-gradient(135deg, #2563eb, #14b8a6); border: none; border-radius: 14px; padding: 11px 26px; box-shadow: 0 8px 22px rgba(20,184,166,.28); transition: all 200ms ease; }
.mo .primary:hover { box-shadow: 0 12px 30px rgba(20,184,166,.5); }
.mo .primary label { color: #fff; font-weight: 700; }
.mo .ghost { background-image: none; background-color: #111a2e; border: 1px solid #243455; border-radius: 12px; padding: 8px 16px; box-shadow: none; transition: all 200ms ease; }
.mo .ghost:hover { border-color: #4d86f7; background-color: #172544; }
.mo .flat { background-image: none; background-color: transparent; border: none; box-shadow: none; padding: 4px 8px; border-radius: 8px; }
.mo .flat:hover { background-color: #1d2a47; }
.mo entry { background-color: #0a0f1c; color: #e8eef9; border: 1px solid #2a3b5e; border-radius: 12px; padding: 10px 12px; transition: all 200ms ease; }
.mo entry:focus { border-color: #4d86f7; box-shadow: 0 0 0 3px rgba(77,134,247,.25); }
.mo checkbutton label { color: #b6c5dd; }
.mo .err { color: #fb7185; }
scrolledwindow, scrolledwindow viewport { background: transparent; }
"""

class Banner(Gtk.DrawingArea):
    """Slowly drifting coloured light behind the title, with a gentle pulse around the logo."""
    def __init__(self, colors, height=190):
        super().__init__(); self.set_size_request(-1, height); self.colors = colors; self.t = 0.0
        self.connect("draw", self.on_draw); self.add_tick_callback(self.tick)
    def tick(self, w, clock): self.t = clock.get_frame_time() / 1e6; self.queue_draw(); return True
    def on_draw(self, w, cr):
        W, H = self.get_allocated_width(), self.get_allocated_height()
        for i, c in enumerate(self.colors):
            r, g, b = hexrgb(c); x = W * (0.2 + 0.6 * (0.5 + 0.5 * math.sin(self.t * 0.35 + i * 2.1))); y = H * (0.35 + 0.4 * (0.5 + 0.5 * math.cos(self.t * 0.28 + i * 1.7)))
            rad = max(W, H) * (0.45 + 0.08 * math.sin(self.t * 0.6 + i))
            g_ = cairo.RadialGradient(x, y, 0, x, y, rad); g_.add_color_stop_rgba(0, r, g, b, 0.30); g_.add_color_stop_rgba(1, r, g, b, 0)
            cr.set_source(g_); cr.paint()
        return False

class Ring(Gtk.DrawingArea):
    """The logo inside a ring. mode 'progress': ring fills to .target (eased); 'busy': a light runs around it; .done draws a check mark."""
    def __init__(self, size=230, logo="minesword-office"):
        super().__init__(); self.set_size_request(size, size); self.size = size; self.logo = pix(logo, int(size * 0.55)); self.mode = "busy"; self.target = 0.0; self.shown = 0.0
        self.done = 0.0; self.t = 0.0; self.running = False; self.label = ""; self.connect("draw", self.on_draw); self.add_tick_callback(self.tick)
    def tick(self, w, clock):
        self.t = clock.get_frame_time() / 1e6; self.shown += (self.target - self.shown) * 0.08
        if self.done and self.done < 1: self.done = min(1.0, self.done + 0.03)
        self.queue_draw(); return True
    def on_draw(self, w, cr):
        S = self.size; c = S / 2; R = S * 0.44; cr.set_line_cap(cairo.LINE_CAP_ROUND)
        pulse = 1 + 0.025 * math.sin(self.t * 2.2)
        g = cairo.RadialGradient(c, c, R * 0.3, c, c, R * 1.25); g.add_color_stop_rgba(0, 0.15, 0.45, 0.95, 0.30 + 0.1 * math.sin(self.t * 2.2)); g.add_color_stop_rgba(1, 0.1, 0.6, 0.6, 0); cr.set_source(g); cr.paint()
        cr.set_line_width(8); cr.set_source_rgba(1, 1, 1, 0.07); cr.arc(c, c, R, 0, 2 * math.pi); cr.stroke()
        a0 = -math.pi / 2
        if self.mode == "progress" or self.done:
            f = 1.0 if self.done else max(0.015, min(1.0, self.shown))
            lg = cairo.LinearGradient(0, 0, S, S); lg.add_color_stop_rgb(0, 0.15, 0.39, 0.92); lg.add_color_stop_rgb(1, 0.08, 0.72, 0.65); cr.set_source(lg); cr.set_line_width(9)
            cr.arc(c, c, R, a0, a0 + 2 * math.pi * f); cr.stroke()
        if self.mode == "busy" and not self.done:
            a = self.t * 3.2
            for k in range(14):
                al = (1 - k / 14) ** 2; cr.set_source_rgba(0.3, 0.75, 0.95, al * 0.9); cr.set_line_width(9)
                cr.arc(c, c, R, a - k * 0.06 - 0.06, a - k * 0.06); cr.stroke()
        if self.logo:
            cr.save(); cr.translate(c, c); cr.scale(pulse, pulse); w_, h_ = self.logo.get_width(), self.logo.get_height()
            Gdk.cairo_set_source_pixbuf(cr, self.logo, -w_ / 2, -h_ / 2); cr.paint(); cr.restore()
        if self.mode == "progress" and not self.done:
            lay = self.create_pango_layout(num(int(round(self.shown * 100))) + ("٪" if FA else "%")); lay.set_font_description(Pango.FontDescription("Sans Bold %d" % int(S * 0.075)))
            tw, th = lay.get_pixel_size(); cr.set_source_rgba(1, 1, 1, 0.95); cr.move_to(c - tw / 2, c + R * 0.62 - th / 2); PangoCairo.show_layout(cr, lay)
        if self.done:
            p = ease(min(1, self.done)); cr.set_source_rgba(0.13, 0.77, 0.37, p); cr.set_line_width(10); cr.move_to(c + R * 0.28, c + R * 0.42); cr.line_to(c + R * 0.42, c + R * 0.58)
            cr.line_to(c + R * 0.72, c + R * 0.2); cr.stroke()
        return False

def lbl(text, cls=None, wrap=False, xalign=0.5, maxw=None):
    l = Gtk.Label(label=text); l.set_xalign(xalign); l.set_line_wrap(wrap); l.set_justify(Gtk.Justification.CENTER if xalign == 0.5 else Gtk.Justification.LEFT)
    if maxw: l.set_max_width_chars(maxw); l.set_ellipsize(Pango.EllipsizeMode.END if not wrap else Pango.EllipsizeMode.NONE)
    if cls: l.get_style_context().add_class(cls)
    return l
def reveal(child, kind=Gtk.RevealerTransitionType.SLIDE_UP, ms=450):
    r = Gtk.Revealer(); r.set_transition_type(kind); r.set_transition_duration(ms); r.add(child); return r
def stagger(revs, first=120, gap=70):
    for i, r in enumerate(revs): GLib.timeout_add(first + gap * i, lambda r=r: (r.set_reveal_child(True), False)[1])

class Hub(Gtk.Window):
    def __init__(self, after=None):
        super().__init__(title="Minesword Office"); self.set_default_size(1000, 700); self.set_position(Gtk.WindowPosition.CENTER)
        self.get_style_context().add_class("mo"); p = pix("minesword-office", 128)
        if p: self.set_icon(p)
        prov = Gtk.CssProvider(); prov.load_from_data(CSS.encode()); Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.pending = after; self.app_stack = None; self.nav = []
        ov = Gtk.Overlay(); self.add(ov); self.stack = Gtk.Stack(); self.stack.set_transition_duration(420); ov.add(self.stack)
        self.lang_btn = Gtk.Button(label="English" if FA else "فارسی"); self.lang_btn.get_style_context().add_class("ghost"); self.lang_btn.connect("clicked", self.switch_lang)
        self.lang_btn.set_halign(Gtk.Align.END); self.lang_btn.set_valign(Gtk.Align.START); self.lang_btn.set_margin_top(16); self.lang_btn.set_margin_start(20); self.lang_btn.set_margin_end(20); ov.add_overlay(self.lang_btn)
        self.connect("destroy", Gtk.main_quit)
        self.stack.add_named(self.build_install(), "install"); self.stack.add_named(self.build_home(), "home"); self.app_holder = Gtk.Box(); self.stack.add_named(self.app_holder, "app")
        self.stack.add_named(self.build_opening(), "opening")
        self.drag_dest_set(Gtk.DestDefaults.ALL, [Gtk.TargetEntry.new("text/uri-list", 0, 0)], Gdk.DragAction.COPY); self.connect("drag-data-received", self.on_drop)
        self.show_all()
        if self.pending and not O.installed(): self.go("install")
        elif self.pending: self.go("home"); self.run_pending()
        else: self.go("home")

    def go(self, name, direction=0):
        """direction 1 = deeper (slides in from the reading-end), -1 = back, 0 = fade."""
        kind = Gtk.StackTransitionType.CROSSFADE
        if direction: kind = Gtk.StackTransitionType.SLIDE_LEFT if (direction > 0) != FA else Gtk.StackTransitionType.SLIDE_RIGHT
        self.stack.set_visible_child_full(name, kind)
        if name == "home": self.play_home()
        self.lang_btn.set_visible(name in ("home", "app"))

    def switch_lang(self, *_):
        os.makedirs(os.path.dirname(LANGF), exist_ok=True); open(LANGF, "w").write("en" if FA else "fa"); os.execv(sys.executable, [sys.executable] + sys.argv)

    def on_drop(self, w, ctx, x, y, data, info, time):
        from urllib.parse import unquote, urlparse
        for u in data.get_uris():
            p = unquote(urlparse(u).path); a = O.app_for(p)
            if a: self.open_it(p, a); break

    # ----- download page -----
    def build_install(self):
        b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14); b.set_valign(Gtk.Align.CENTER); b.set_halign(Gtk.Align.CENTER); b.set_size_request(560, -1)
        self.ring = Ring(250); self.ring.set_halign(Gtk.Align.CENTER); b.pack_start(self.ring, False, False, 0)
        b.pack_start(lbl("Minesword Office", "title"), False, False, 0)
        self.inst_text = lbl(L("Minesword Office needs its office engine (about %s MB). It is downloaded only once. After that everything works offline." % num(O.APPROX_MB),
                               "ماین‌سورد آفیس برای کار کردن به موتور آفیس خود (حدود %s مگابایت) نیاز دارد. فقط یک بار دانلود می‌شود و بعد از آن بدون اینترنت کار می‌کند." % num(O.APPROX_MB)), "sub", True)
        b.pack_start(self.inst_text, False, False, 0)
        self.inst_state = lbl("", "dim", True); b.pack_start(self.inst_state, False, False, 0)
        self.inst_err = lbl("", "err", True); b.pack_start(self.inst_err, False, False, 0)
        self.btn = Gtk.Button(label=L("Download and install", "دانلود و نصب")); self.btn.get_style_context().add_class("primary"); self.btn.set_halign(Gtk.Align.CENTER)
        self.btn.connect("clicked", lambda *_: self.start_install()); b.pack_start(self.btn, False, False, 6)
        return b

    def start_install(self):
        self.btn.set_sensitive(False); self.inst_err.set_text(""); self.failed = None; self.ring.mode = "busy"; self.ring.target = 0; self.ring.shown = 0
        self.inst_state.set_text(L("Starting...", "در حال شروع..."))
        def on_line(l):
            if l.startswith("PCT "):
                n = int(l.split(" ", 2)[1]); self.ring.mode = "progress"; self.ring.target = n / 100
                self.inst_state.set_text(L("Downloading... please keep the internet connected", "در حال دانلود... اینترنت را وصل نگه دارید") if n < 60 else L("Installing...", "در حال نصب..."))
            elif l.startswith("ERR "): self.failed = l[4:]
        def on_done(rc):
            self.btn.set_sensitive(True)
            if rc == 0 and O.installed():
                O.tune_profile(); self.ring.mode = "progress"; self.ring.target = 1.0; self.inst_state.set_text(L("Ready!", "آماده شد!"))
                GLib.timeout_add(900, lambda: (setattr(self.ring, "done", 0.01), False)[1]); GLib.timeout_add(2100, lambda: (self.after_install(), False)[1])
            else:
                self.ring.mode = "busy"; self.ring.target = 0; self.inst_state.set_text("")
                self.inst_err.set_text(L("Could not download the engine. Check the internet connection and try again.", "دانلود موتور انجام نشد. اتصال اینترنت را بررسی و دوباره تلاش کنید.") if not self.failed or rc in (126, 127) else self.failed)
                self.btn.set_label(L("Try again", "تلاش دوباره"))
        stream_cmd(admin_cmd("office-install"), on_line, on_done)

    def after_install(self):
        if self.pending: self.run_pending()
        else: self.go("home")

    # ----- opening -----
    def build_opening(self):
        b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16); b.set_valign(Gtk.Align.CENTER); b.set_halign(Gtk.Align.CENTER)
        self.open_ring = Ring(220); self.open_ring.set_halign(Gtk.Align.CENTER); b.pack_start(self.open_ring, False, False, 0)
        self.open_title = lbl("", "h2", True, maxw=50); b.pack_start(self.open_title, False, False, 0)
        b.pack_start(lbl(L("Getting everything ready...", "در حال آماده‌سازی..."), "dim"), False, False, 0); return b

    def run_pending(self):
        a, self.pending = self.pending, None
        if a: self.open_it(*a)

    def open_it(self, path=None, app=None):
        if not O.installed():
            self.pending = (path, app); self.go("install"); return
        O.tune_profile(); a = O.BY_ID.get(app or "doc")
        if path: O.add_recent(path)
        self.open_title.set_text(os.path.basename(path) if path else nm(a)); self.go("opening")
        subprocess.Popen(O.launch_cmd(path, app), start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        n = {"i": 0}
        def poll():
            n["i"] += 1
            try: seen = subprocess.run(["wmctrl", "-lx"], capture_output=True, text=True, timeout=2).stdout.lower()
            except Exception: seen = ""
            up = "libreoffice" in seen or "soffice" in seen
            if up or n["i"] > (40 if seen else 14): GLib.timeout_add(500, self.fade_out); return False
            return True
        GLib.timeout_add(500, poll)

    def fade_out(self):
        tween(self, 450, lambda t: self.set_opacity(1 - t), self.destroy); return False

    # ----- start screen -----
    def build_home(self):
        b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); self.banner = Banner(["#2563eb", "#14b8a6", "#a855f7"], 210)
        ov = Gtk.Overlay(); ov.add(self.banner)
        head = Gtk.Box(spacing=22); head.set_halign(Gtk.Align.CENTER); head.set_valign(Gtk.Align.CENTER)
        self.head_ring = Ring(150); self.head_ring.set_size_request(150, 150); head.pack_start(self.head_ring, False, False, 0)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2); col.set_valign(Gtk.Align.CENTER)
        col.pack_start(lbl("Minesword Office", "title", xalign=0), False, False, 0); col.pack_start(lbl(L("What do you want to make today?", "امروز می‌خواهید چه چیزی بسازید؟"), "ask", xalign=0), False, False, 0)
        head.pack_start(col, False, False, 0); ov.add_overlay(head); b.pack_start(ov, False, False, 0)
        fb = Gtk.FlowBox(); fb.set_selection_mode(Gtk.SelectionMode.NONE); fb.set_max_children_per_line(4); fb.set_min_children_per_line(2); fb.set_homogeneous(True)
        fb.set_row_spacing(16); fb.set_column_spacing(16); fb.set_valign(Gtk.Align.START); fb.set_margin_start(36); fb.set_margin_end(36); fb.set_margin_top(6)
        self.tile_revs = []
        for a in O.APPS:
            t = Gtk.Button(); t.set_relief(Gtk.ReliefStyle.NONE); t.get_style_context().add_class("tile")
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4); ic = image("minesword-office-" + a["id"], 64); ic.set_margin_bottom(8); v.pack_start(ic, False, False, 0)
            v.pack_start(lbl(nm(a), "tname"), False, False, 0); v.pack_start(lbl(desc(a), "sub", True), False, False, 0); v.pack_start(lbl(like(a), "dim"), False, False, 0); t.add(v)
            t.connect("clicked", lambda _b, a=a: self.show_app(a))
            t.connect("enter-notify-event", lambda w, e, ic=ic: self.lift(ic, True)); t.connect("leave-notify-event", lambda w, e, ic=ic: self.lift(ic, False))
            r = reveal(t); self.tile_revs.append(r); fb.add(r)
        bx = Gtk.ScrolledWindow(); bx.add(fb); bx.set_vexpand(True); bx.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC); b.pack_start(bx, True, True, 0)
        of = Gtk.Button(label=L("Open a file...", "باز کردن یک فایل...")); of.get_style_context().add_class("ghost"); of.set_halign(Gtk.Align.CENTER); of.set_margin_bottom(18); of.set_margin_top(6)
        of.connect("clicked", lambda *_: self.pick_file(None)); b.pack_start(of, False, False, 0); return b

    def lift(self, ic, up):
        a, z = (8, 0) if up else (0, 8)
        tween(ic, 180, lambda t: (ic.set_margin_bottom(int(a + (z - a) * t)), ic.set_margin_top(int(z * 0 + (8 - a - (z - a) * t)))))

    def play_home(self):
        for r in self.tile_revs: r.set_reveal_child(False)
        stagger(self.tile_revs)

    # ----- one app: new + recent -----
    def show_app(self, a):
        for c in self.app_holder.get_children(): self.app_holder.remove(c)
        col = hexrgb(a["color"]); b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14); b.set_hexpand(True)
        ov = Gtk.Overlay(); ov.add(Banner([a["color"], "#0a0f1c", a["color"]], 150)); top = Gtk.Box(spacing=18); top.set_halign(Gtk.Align.CENTER); top.set_valign(Gtk.Align.CENTER)
        top.pack_start(image("minesword-office-" + a["id"], 84), False, False, 0)
        c1 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); c1.set_valign(Gtk.Align.CENTER); c1.pack_start(lbl(nm(a), "title", xalign=0), False, False, 0); c1.pack_start(lbl(desc(a) + "  ·  " + like(a), "ask", xalign=0), False, False, 0)
        top.pack_start(c1, False, False, 0); ov.add_overlay(top)
        back = Gtk.Button(label=L("< Back", "> بازگشت")); back.get_style_context().add_class("ghost"); back.set_halign(Gtk.Align.START); back.set_valign(Gtk.Align.START); back.set_margin_top(16); back.set_margin_start(20); back.set_margin_end(20)
        back.connect("clicked", lambda *_: self.go("home", -1)); ov.add_overlay(back); b.pack_start(ov, False, False, 0)
        body = Gtk.Box(spacing=22); body.set_border_width(26); b.pack_start(body, True, True, 0)
        revs = []
        # left: start something new
        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12); left.set_size_request(360, -1); left.get_style_context().add_class("card")
        left.pack_start(lbl(L("Start", "شروع"), "h2", xalign=0), False, False, 0)
        if a["id"] in ("pdf", "base"):
            left.pack_start(lbl(L("Open a PDF to read, mark up and edit it.", "یک PDF را باز کنید تا بخوانید، علامت بزنید و ویرایش کنید.") if a["id"] == "pdf" else L("Create a new database with the wizard, or open one you already have.", "با راهنمای ساخت، پایگاه داده‌ی جدید بسازید یا یکی از قبلی‌ها را باز کنید."), "sub", True, xalign=0), False, False, 0)
            if a["id"] == "base":
                nb = Gtk.Button(label=L("+ New database", "+ پایگاه داده جدید")); nb.get_style_context().add_class("primary"); nb.connect("clicked", lambda *_: self.open_it(None, "base")); left.pack_start(nb, False, False, 4)
            ob = Gtk.Button(label=L("Open a file...", "باز کردن فایل...")); ob.get_style_context().add_class("primary" if a["id"] == "pdf" else "ghost"); ob.connect("clicked", lambda *_: self.pick_file(a)); left.pack_start(ob, False, False, 4)
        else:
            left.pack_start(lbl(L("Blank %s" % nm(a).lower(), "%s خالی" % nm(a)), "sub", xalign=0), False, False, 0)
            ent = Gtk.Entry(); ent.set_text(L("Untitled", "بدون عنوان")); ent.set_activates_default(True); left.pack_start(ent, False, False, 0)
            rtl = Gtk.CheckButton(label=L("Right-to-left (Persian, Arabic)", "راست‌به‌چپ (فارسی، عربی)")) if a["id"] in ("doc", "sheet") else None
            if rtl: rtl.set_active(FA); left.pack_start(rtl, False, False, 0)
            left.pack_start(lbl(L("Saved as %s in Documents / Minesword Office" % a["ext"], "با پسوند %s در پوشه‌ی Documents / Minesword Office ذخیره می‌شود" % a["ext"]), "dim", True, xalign=0), False, False, 0)
            mk = Gtk.Button(label=L("+ Create project", "+ ساخت پروژه")); mk.get_style_context().add_class("primary")
            def create(*_):
                p = O.new_project(a["id"], ent.get_text(), rtl=bool(rtl and rtl.get_active())); self.open_it(p, a["id"])
            mk.connect("clicked", create); ent.connect("activate", create); left.pack_start(mk, False, False, 4)
            ob = Gtk.Button(label=L("Open another file...", "باز کردن فایل دیگر...")); ob.get_style_context().add_class("ghost"); ob.connect("clicked", lambda *_: self.pick_file(a)); left.pack_start(ob, False, False, 0)
        lr = reveal(left, Gtk.RevealerTransitionType.SLIDE_RIGHT if not FA else Gtk.RevealerTransitionType.SLIDE_LEFT); lr.set_valign(Gtk.Align.START); body.pack_start(lr, False, False, 0)
        # right: recent projects
        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8); right.pack_start(lbl(L("Recent projects", "پروژه‌های اخیر"), "h2", xalign=0), False, False, 4)
        sw = Gtk.ScrolledWindow(); sw.set_vexpand(True); sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC); lb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8); sw.add(lb); right.pack_start(sw, True, True, 0)
        items = O.projects(a["id"]); rr = []
        if not items: lb.pack_start(lbl(L("Nothing here yet. Your projects will appear in this list.", "هنوز چیزی اینجا نیست. پروژه‌های شما در این فهرست نمایش داده می‌شوند."), "sub", True, xalign=0), False, False, 8)
        for i in items[:30]: rv = reveal(self.project_row(i, lb), Gtk.RevealerTransitionType.SLIDE_DOWN, 380); rr.append(rv); lb.pack_start(rv, False, False, 0)
        body.pack_start(right, True, True, 0)
        self.app_holder.pack_start(b, True, True, 0); self.app_holder.show_all(); self.go("app", 1)
        GLib.timeout_add(200, lambda: (lr.set_reveal_child(True), False)[1]); stagger(rr, 350, 60)

    def project_row(self, i, lb):
        a = O.BY_ID[i["app"]]; bt = Gtk.Button(); bt.set_relief(Gtk.ReliefStyle.NONE); bt.get_style_context().add_class("row"); r = Gtk.Box(spacing=14)
        r.pack_start(image("minesword-office-" + a["id"], 36), False, False, 0)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2); col.set_valign(Gtk.Align.CENTER)
        col.pack_start(lbl(os.path.splitext(os.path.basename(i["path"]))[0], "h2", xalign=0, maxw=40), False, False, 0)
        col.pack_start(lbl("\u2066" + os.path.dirname(i["path"]).replace(os.path.expanduser("~"), "~") + "\u2069", "dim", xalign=0, maxw=60), False, False, 0); r.pack_start(col, True, True, 0)
        r.pack_end(lbl(num(O.ago(i["time"], fa=FA)), "sub"), False, False, 0)
        r.pack_end(lbl(os.path.splitext(i["path"])[1].lstrip(".").upper(), "badge"), False, False, 0); bt.add(r)
        bt.connect("clicked", lambda *_: self.open_it(i["path"], i["app"])); return bt

    def pick_file(self, a):
        d = Gtk.FileChooserDialog(title=L("Open", "باز کردن"), transient_for=self, action=Gtk.FileChooserAction.OPEN)
        d.add_buttons(L("Cancel", "لغو"), Gtk.ResponseType.CANCEL, L("Open", "باز کردن"), Gtk.ResponseType.OK)
        d.set_current_folder(O.DOCS if os.path.isdir(O.DOCS) else os.path.expanduser("~"))
        f = Gtk.FileFilter(); f.set_name(L("Office files", "فایل‌های آفیس"))
        for e in (a["open"] if a else list(O.EXT_APP)): f.add_pattern("*" + e); f.add_pattern("*" + e.upper())
        d.add_filter(f)
        if d.run() == Gtk.ResponseType.OK:
            p = d.get_filename(); d.destroy(); k = O.app_for(p)
            if k: self.open_it(p, k)
        else: d.destroy()

def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv); after = None
    try: O.register_user()
    except Exception: pass
    if "--register" in argv: return 0
    if "--open" in argv or (argv and not argv[0].startswith("--")):
        p = os.path.abspath(argv[argv.index("--open") + 1] if "--open" in argv else argv[0]); app = O.app_for(p)
        if not app: print("Minesword Office cannot open this kind of file."); return 2
        after = (p, app)
    elif "--new" in argv:
        app = argv[argv.index("--new") + 1]
        if app in O.BY_ID: after = (None, app) if app in ("base", "pdf") else (O.new_project(app, L("Untitled", "بدون عنوان")), app)
    Hub(after); Gtk.main(); return 0

if __name__ == "__main__": sys.exit(main())
