"""LMG Sidebar widgets: 60+ small widgets for the sidebar (or for the desktop). Every widget is a tiny object with .root (a GTK widget) and update().
The registry REG is what the editor lists; the layout lives in ~/.config/lmg/sidebar.json (see sidebar_layout)."""
try:
    from look_engine import tint as _T
except Exception:
    _T = lambda c: c
import datetime, json, math, os, platform, random, re, shutil, subprocess, threading, time
import psutil
from lmgcommon import *

FA = lambda: current_language() == "fa"
def tr(en, fa): return fa if FA() else en
_FD = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
def num(s): return str(s).translate(_FD) if FA() else str(s)

JM_FA = ["فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور", "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند"]
WD_FA = ["دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه", "شنبه", "یکشنبه"]

def g2j(gy, gm, gd):
    """Gregorian -> Jalali (Persian) date."""
    gdm = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334]
    gy2 = gy + 1 if gm > 2 else gy
    days = 355666 + 365 * gy + (gy2 + 3) // 4 - (gy2 + 99) // 100 + (gy2 + 399) // 400 + gd + gdm[gm - 1]
    jy = -1595 + 33 * (days // 12053); days %= 12053
    jy += 4 * (days // 1461); days %= 1461
    if days > 365: jy += (days - 1) // 365; days = (days - 1) % 365
    if days < 186: jm, jd = 1 + days // 31, 1 + days % 31
    else: jm, jd = 7 + (days - 186) // 30, 1 + (days - 186) % 30
    return jy, jm, jd

# ------------------------------------------------------------------ base pieces
class Graph(Gtk.DrawingArea):
    def __init__(self, color, height=54):
        super().__init__(); self.set_size_request(-1, height); self.data = [0.0] * 60; self.color = color
    def push(self, v):
        self.data.append(max(0.0, min(1.0, v))); self.data = self.data[-60:]; self.queue_draw()
    def do_draw(self, cr):
        w, h = self.get_allocated_width(), self.get_allocated_height(); r, g, b = self.color
        cr.set_source_rgba(0.04, 0.08, 0.16, 0.9); cr.rectangle(0, 0, w, h); cr.fill()
        cr.set_source_rgba(r, g, b, 0.18); cr.move_to(0, h)
        for i, v in enumerate(self.data): cr.line_to(i * w / 59.0, h - v * (h - 4))
        cr.line_to(w, h); cr.close_path(); cr.fill()
        cr.set_source_rgba(r, g, b, 1); cr.set_line_width(1.6)
        for i, v in enumerate(self.data): (cr.move_to if i == 0 else cr.line_to)(i * w / 59.0, h - v * (h - 4))
        cr.stroke(); return False

class Card(Gtk.Box):
    def __init__(self, title=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=4); self.get_style_context().add_class("lmg-wcard")
        if title:
            self.head = Gtk.Label(label=title, xalign=0); self.head.get_style_context().add_class("lmg-wtitle"); self.head.set_ellipsize(3); self.pack_start(self.head, False, False, 0)

def label(text="", xalign=0, wrap=False, cls=None):
    l = Gtk.Label(label=text, xalign=xalign); l.set_ellipsize(3); l.set_max_width_chars(36)
    if wrap: l.set_line_wrap(True); l.set_ellipsize(0)
    if cls: l.get_style_context().add_class(cls)
    return l

class Bg:
    """Run a slow function (a command) off the GTK thread; the newest result is handed to cb on the GTK thread. One at a time."""
    def __init__(self, fn, cb): self.fn, self.cb, self.busy = fn, cb, False
    def go(self):
        if self.busy: return
        self.busy = True
        def work():
            try: r = self.fn()
            except Exception: r = None
            self.busy = False; GLib.idle_add(self.cb, r)
        threading.Thread(target=work, daemon=True).start()

def sh(cmd, timeout=3):
    try: return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stdout
    except Exception: return ""

class Wd:
    """Base of every widget. `every` = seconds between update() calls. hidden=True makes the sidebar leave the widget out (no battery, no fans...)."""
    every = 1
    def __init__(self, title=None): self.root = Card(title); self.hidden = False
    def update(self): pass

class TextW(Wd):
    def __init__(self, title, fn, every=1, big=False, bg=False):
        super().__init__(title); self.fn, self.every, self.bg = fn, every, bg
        self.l = label("", wrap=True, cls="lmg-wbig" if big else None); self.root.pack_start(self.l, False, False, 0)
        self._b = Bg(fn, self._set) if bg else None
    def _set(self, r): self.l.set_text(r if r is not None else "-")
    def update(self):
        if self._b: self._b.go()
        else:
            try: self._set(self.fn())
            except Exception: self._set("-")

class BarW(Wd):
    """fn() -> (fraction 0..1, text) or None to hide."""
    def __init__(self, title, fn, every=2):
        super().__init__(title); self.fn, self.every = fn, every
        self.bar = Gtk.ProgressBar(); self.bar.set_show_text(False); self.l = label(""); self.root.pack_start(self.l, False, False, 0); self.root.pack_start(self.bar, False, False, 0)
    def update(self):
        try: r = self.fn()
        except Exception: r = None
        if r is None: self.hidden = True; return
        self.hidden = False; self.bar.set_fraction(max(0, min(1, r[0]))); self.l.set_text(r[1])

class GraphW(Wd):
    def __init__(self, title, fn, color, every=1):
        super().__init__(None); self.fn, self.every = fn, every; self.l = label(title, cls="lmg-wtitle"); self.g = Graph(color)
        self.root.pack_start(self.l, False, False, 0); self.root.pack_start(self.g, False, False, 0)
    def update(self):
        try: f, text = self.fn()
        except Exception: return
        self.g.push(f); self.l.set_text(text)

class ListW(Wd):
    def __init__(self, title, fn, n=3, every=3):
        super().__init__(title); self.fn, self.every = fn, every; self.ls = [label("") for _ in range(n)]
        for l in self.ls: self.root.pack_start(l, False, False, 0)
    def update(self):
        try: rows = self.fn()
        except Exception: rows = []
        for i, l in enumerate(self.ls): l.set_text(rows[i] if i < len(rows) else "")

class ButtonsW(Wd):
    def __init__(self, title, items):
        super().__init__(title); box = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, max_children_per_line=3, column_spacing=6, row_spacing=6, homogeneous=True); self.root.pack_start(box, False, False, 0)
        for text, icon, cmd in items:
            b = Gtk.Button(); b.get_style_context().add_class("lmg-sbtn"); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            v.pack_start(Gtk.Image.new_from_icon_name(icon, Gtk.IconSize.LARGE_TOOLBAR), False, False, 0); l = Gtk.Label(label=text); l.set_ellipsize(3); l.set_max_width_chars(9); v.pack_start(l, False, False, 0); b.add(v)
            b.connect("clicked", lambda _b, c=cmd: launch_app(c) if isinstance(c, list) else c()); box.add(b)

# ------------------------------------------------------------------ data helpers
_prev = {}
def rate(key, value):
    """bytes/s since the last call for the same key."""
    now = time.monotonic(); old = _prev.get(key); _prev[key] = (now, value)
    return max(0.0, (value - old[1]) / (now - old[0])) if old and now > old[0] else 0.0

def speed(b): return human(b) + "/s"
def cpu_temp():
    try:
        best = None
        for name, ents in (psutil.sensors_temperatures() or {}).items():
            for e in ents:
                if name in ("coretemp", "k10temp", "cpu_thermal", "zenpower", "acpitz") or "cpu" in (e.label or "").lower() or "package" in (e.label or "").lower():
                    best = max(best or 0, e.current)
        return best
    except Exception: return None
def local_ip():
    for n, a in psutil.net_if_addrs().items():
        if n == "lo": continue
        for x in a:
            if x.family.name == "AF_INET": return "%s  %s" % (n, x.address)
    return tr("Not connected", "متصل نیست")
def top_procs(key, n=3):
    rows = []
    for p in psutil.process_iter(["name", "cpu_percent", "memory_info"]):
        try: rows.append((p.info["cpu_percent"] or 0.0, (p.info["memory_info"].rss if p.info["memory_info"] else 0), p.info["name"] or "?"))
        except Exception: pass
    rows.sort(key=lambda r: -r[0 if key == "cpu" else 1])
    return [("%s  %s" % (r[2][:22], ("%.0f%%" % r[0]) if key == "cpu" else human(r[1]))) for r in rows[:n]]
def uptime_text():
    s = int(time.time() - psutil.boot_time()); d, s = divmod(s, 86400); h, s = divmod(s, 3600); m = s // 60
    return num(("%dd " % d if d else "") + "%dh %dm" % (h, m)) if not FA() else num(("%d روز " % d if d else "") + "%d ساعت %d دقیقه" % (h, m))
def pactl_vol():
    m = re.search(r"(\d+)%", sh(["pactl", "get-sink-volume", "@DEFAULT_SINK@"])); return int(m.group(1)) if m else None
def backlight():
    for d in (os.listdir("/sys/class/backlight") if os.path.isdir("/sys/class/backlight") else []):
        try:
            cur = int(open("/sys/class/backlight/%s/brightness" % d).read()); mx = int(open("/sys/class/backlight/%s/max_brightness" % d).read()); return d, cur, mx
        except Exception: pass
    return None
def dir_size(path, limit=3000):
    total = n = 0
    try:
        for e in os.scandir(path):
            n += 1
            if n > limit: break
            try: total += e.stat(follow_symlinks=False).st_size
            except OSError: pass
    except OSError: pass
    return total, n

# ------------------------------------------------------------------ custom widgets
class ClockDigital(Wd):
    def __init__(self):
        super().__init__(None); self.t = label("", xalign=0.5, cls="lmg-wclock"); self.d = label("", xalign=0.5, cls="lmg-wtitle"); self.root.pack_start(self.t, False, False, 0); self.root.pack_start(self.d, False, False, 0)
    def update(self):
        n = datetime.datetime.now(); self.t.set_text(num(n.strftime("%H:%M:%S"))); self.d.set_text(num(n.strftime("%A  %d %B %Y")) if not FA() else self.jalali_line(n))
    @staticmethod
    def jalali_line(n):
        y, m, d = g2j(n.year, n.month, n.day); return num("%s %d %s %d" % (WD_FA[n.weekday()], d, JM_FA[m - 1], y))

class ClockAnalog(Wd):
    def __init__(self):
        super().__init__(None); self.da = Gtk.DrawingArea(); self.da.set_size_request(-1, 150); self.da.connect("draw", self.draw); self.root.pack_start(self.da, False, False, 0)
    def update(self): self.da.queue_draw()
    def draw(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height(); r = min(W, H) / 2 - 8; cx, cy = W / 2, H / 2; n = datetime.datetime.now()
        cr.set_source_rgba(*_T((0.05, 0.1, 0.22)), 0.9); cr.arc(cx, cy, r, 0, 6.2832); cr.fill(); cr.set_source_rgba(*_T((0.3, 0.7, 1.0)), 1); cr.set_line_width(2); cr.arc(cx, cy, r, 0, 6.2832); cr.stroke()
        for i in range(12):
            a = i * math.pi / 6; cr.move_to(cx + math.sin(a) * r * 0.86, cy - math.cos(a) * r * 0.86); cr.line_to(cx + math.sin(a) * r * 0.95, cy - math.cos(a) * r * 0.95); cr.stroke()
        for frac, ln, wd, col in (((n.hour % 12 + n.minute / 60) / 12, 0.5, 4, (1, 1, 1)), ((n.minute + n.second / 60) / 60, 0.75, 3, (0.7, 0.9, 1)), (n.second / 60, 0.85, 1.5, (0.2, 0.8, 1))):
            a = frac * 2 * math.pi; cr.set_source_rgb(*col); cr.set_line_width(wd); cr.move_to(cx, cy); cr.line_to(cx + math.sin(a) * r * ln, cy - math.cos(a) * r * ln); cr.stroke()
        return False

class Calendar(Wd):
    every = 60
    def __init__(self):
        super().__init__(None); self.c = Gtk.Calendar(); self.c.set_property("show-week-numbers", False); self.root.pack_start(self.c, False, False, 0)
    def update(self):
        n = datetime.date.today()
        if (self.c.get_date()[0], self.c.get_date()[1] + 1) != (n.year, n.month): self.c.select_month(n.month - 1, n.year); self.c.select_day(n.day)

class Stopwatch(Wd):
    def __init__(self):
        super().__init__(tr("Stopwatch", "کرنومتر")); self.run = False; self.t0 = 0.0; self.acc = 0.0; self.l = label("00:00.0", cls="lmg-wclock")
        self.root.pack_start(self.l, False, False, 0); r = Gtk.Box(spacing=6); self.b = Gtk.Button(label=tr("Start", "شروع")); self.b.connect("clicked", self.toggle)
        z = Gtk.Button(label=tr("Reset", "صفر")); z.connect("clicked", self.reset); r.pack_start(self.b, True, True, 0); r.pack_start(z, True, True, 0); self.root.pack_start(r, False, False, 0)
    def toggle(self, *_):
        if self.run: self.acc += time.monotonic() - self.t0; self.run = False; self.b.set_label(tr("Start", "شروع"))
        else: self.t0 = time.monotonic(); self.run = True; self.b.set_label(tr("Stop", "توقف"))
    def reset(self, *_): self.run = False; self.acc = 0.0; self.b.set_label(tr("Start", "شروع")); self.update()
    def update(self):
        s = self.acc + ((time.monotonic() - self.t0) if self.run else 0); self.l.set_text(num("%02d:%02d.%d" % (s // 60, s % 60, (s * 10) % 10)))

class Countdown(Wd):
    def __init__(self, title=None, minutes=5, kind="timer"):
        super().__init__(title or tr("Timer", "تایمر")); self.left = minutes * 60; self.base = minutes * 60; self.run = False; self.t0 = 0.0; self.kind = kind
        self.l = label("", cls="lmg-wclock"); self.root.pack_start(self.l, False, False, 0)
        r = Gtk.Box(spacing=6); self.sp = Gtk.SpinButton.new_with_range(1, 180, 1); self.sp.set_value(minutes); self.sp.connect("value-changed", self.setmin); self.b = Gtk.Button(label=tr("Start", "شروع")); self.b.connect("clicked", self.toggle)
        r.pack_start(self.sp, False, False, 0); r.pack_start(self.b, True, True, 0); self.root.pack_start(r, False, False, 0); self.update()
    def setmin(self, sp):
        if not self.run: self.base = self.left = int(sp.get_value()) * 60; self.update()
    def toggle(self, *_):
        if self.run: self.left = max(0, self.left - (time.monotonic() - self.t0)); self.run = False; self.b.set_label(tr("Start", "شروع"))
        else:
            if self.left <= 0: self.left = self.base
            self.t0 = time.monotonic(); self.run = True; self.b.set_label(tr("Pause", "مکث"))
    def update(self):
        s = max(0, self.left - ((time.monotonic() - self.t0) if self.run else 0)); self.l.set_text(num("%02d:%02d" % (s // 60, s % 60)))
        if self.run and s <= 0:
            self.run = False; self.left = 0; self.b.set_label(tr("Start", "شروع"))
            subprocess.Popen(["notify-send", "-a", "LMG", "-i", "alarm-symbolic", tr("Time is up", "زمان تمام شد"), tr("Your %s has finished.", "%s شما تمام شد.") % (self.root.head.get_text() if hasattr(self.root, "head") else "")], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

class Notes(Wd):
    every = 30
    def __init__(self):
        super().__init__(tr("Notes", "یادداشت")); self.path = os.path.expanduser("~/.config/lmg/sidebar-notes.txt"); self.tv = Gtk.TextView(); self.tv.set_wrap_mode(Gtk.WrapMode.WORD_CHAR); self.tv.set_size_request(-1, 90)
        try: self.tv.get_buffer().set_text(open(self.path, encoding="utf-8").read())
        except OSError: pass
        self.tv.get_buffer().connect("changed", self.changed); self._tid = 0; sw = Gtk.ScrolledWindow(); sw.set_min_content_height(90); sw.add(self.tv); self.root.pack_start(sw, False, False, 0)
    def changed(self, *_):
        if self._tid: GLib.source_remove(self._tid)
        self._tid = GLib.timeout_add(800, self.save)
    def save(self):
        self._tid = 0; b = self.tv.get_buffer()
        try: os.makedirs(os.path.dirname(self.path), exist_ok=True); open(self.path, "w", encoding="utf-8").write(b.get_text(b.get_start_iter(), b.get_end_iter(), True))
        except OSError: pass
        return False

class Todo(Wd):
    every = 3600
    def __init__(self):
        super().__init__(tr("To-do", "کارها")); self.path = os.path.expanduser("~/.config/lmg/sidebar-todo.json")
        try: self.items = json.load(open(self.path, encoding="utf-8"))[:30]
        except Exception: self.items = []
        self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2); self.root.pack_start(self.box, False, False, 0)
        self.e = Gtk.Entry(); self.e.set_placeholder_text(tr("Add a task and press Enter", "کار جدید را بنویسید و Enter بزنید")); self.e.connect("activate", self.add); self.root.pack_start(self.e, False, False, 0); self.draw()
    def save(self):
        try: os.makedirs(os.path.dirname(self.path), exist_ok=True); json.dump(self.items, open(self.path, "w", encoding="utf-8"), ensure_ascii=False)
        except OSError: pass
    def add(self, e):
        t_ = e.get_text().strip()
        if t_: self.items.append([t_[:80], False]); e.set_text(""); self.save(); self.draw()
    def draw(self):
        for c in self.box.get_children(): self.box.remove(c)
        for i, (txt, done) in enumerate(self.items):
            r = Gtk.Box(spacing=4); ck = Gtk.CheckButton(label=txt); ck.set_active(done); ck.connect("toggled", lambda b, i=i: self.tog(i, b.get_active()))
            x = Gtk.Button(label="✕"); x.set_relief(Gtk.ReliefStyle.NONE); x.connect("clicked", lambda _b, i=i: self.rm(i)); r.pack_start(ck, True, True, 0); r.pack_end(x, False, False, 0); self.box.pack_start(r, False, False, 0)
        self.box.show_all()
    def tog(self, i, v):
        if i < len(self.items): self.items[i][1] = v; self.save()
    def rm(self, i):
        if i < len(self.items): self.items.pop(i); self.save(); self.draw()

def safe_eval(expr):
    """Calculator: numbers and + - * / ** % ( ) only. Evaluated by walking the syntax tree (no eval) and powers are limited, so nothing can hang the sidebar."""
    import ast, operator
    if not re.fullmatch(r"[0-9+\-*/%().\s^eE]{1,60}", expr or ""): raise ValueError
    ops = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.Mod: operator.mod}
    def ev(n):
        if isinstance(n, ast.Expression): return ev(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool):
            if abs(n.value) > 1e12: raise ValueError
            return n.value
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd)): v = ev(n.operand); return -v if isinstance(n.op, ast.USub) else v
        if isinstance(n, ast.BinOp):
            a, b = ev(n.left), ev(n.right)
            if isinstance(n.op, ast.Pow):
                if abs(b) > 200 or abs(a) > 1e6: raise ValueError
                r = float(a) ** b if isinstance(b, float) or b < 0 else a ** b
            elif type(n.op) in ops: r = ops[type(n.op)](a, b)
            else: raise ValueError
            if isinstance(r, complex) or (isinstance(r, float) and (r != r or abs(r) > 1e300)): raise ValueError
            if isinstance(r, int) and abs(r) > 10 ** 300: raise ValueError
            return r
        raise ValueError
    return ev(ast.parse(expr.replace("^", "**").strip(), mode="eval"))

class Calc(Wd):
    every = 3600
    def __init__(self):
        super().__init__(tr("Calculator", "ماشین‌حساب")); self.e = Gtk.Entry(); self.e.set_placeholder_text("12*(3+4)"); self.l = label("", cls="lmg-wbig"); self.e.connect("activate", self.go)
        self.root.pack_start(self.e, False, False, 0); self.root.pack_start(self.l, False, False, 0)
    def go(self, e):
        try: r = safe_eval(e.get_text()); self.l.set_text("= " + (str(int(r)) if isinstance(r, float) and r == int(r) and abs(r) < 1e15 else str(round(r, 8))))
        except ZeroDivisionError: self.l.set_text(tr("Cannot divide by zero", "تقسیم بر صفر ممکن نیست"))
        except Exception: self.l.set_text(tr("Not a valid sum", "عبارت نامعتبر"))

class Search(Wd):
    every = 3600
    def __init__(self):
        super().__init__(tr("Find an app or file", "جستجوی برنامه یا فایل")); self.e = Gtk.SearchEntry(); self.e.connect("activate", self.go); self.root.pack_start(self.e, False, False, 0)
    def go(self, e):
        q = e.get_text().strip()
        if not q: return
        if shutil.which("xfce4-appfinder"): launch_app(["xfce4-appfinder", "--collapsed"])
        e.set_text("")

class Clipboard(Wd):
    every = 2
    def __init__(self):
        super().__init__(tr("Clipboard history", "تاریخچه کلیپ‌بورد")); self.items = []; self.cb = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD); self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2); self.root.pack_start(self.box, False, False, 0); self._last = None
    def update(self):
        def got(cb, text):
            if text and text != self._last and text.strip(): self._last = text; self.items = [text] + [x for x in self.items if x != text][:4]; self.draw()
        self.cb.request_text(got)
    def draw(self):
        for c in self.box.get_children(): self.box.remove(c)
        for txt in self.items:
            b = Gtk.Button(label=txt.strip().replace("\n", " ")[:40]); b.set_relief(Gtk.ReliefStyle.NONE); b.get_child().set_xalign(0); b.get_child().set_ellipsize(3); b.connect("clicked", lambda _b, t_=txt: self.cb.set_text(t_, -1)); self.box.pack_start(b, False, False, 0)
        self.box.show_all()

class VolumeW(Wd):
    every = 3
    def __init__(self):
        super().__init__(tr("Volume", "صدا")); self.s = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1); self.s.set_draw_value(True); self._lock = False
        self.s.connect("value-changed", self.chg); self.root.pack_start(self.s, False, False, 0); self._b = Bg(pactl_vol, self.got)
    def got(self, v):
        if v is None: self.hidden = True; return
        self.hidden = False; self._lock = True; self.s.set_value(v); self._lock = False
    def chg(self, s):
        if not self._lock: subprocess.Popen(["pactl", "set-sink-volume", "@DEFAULT_SINK@", "%d%%" % int(s.get_value())], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    def update(self): self._b.go()

class BrightnessW(Wd):
    every = 10
    def __init__(self):
        super().__init__(tr("Brightness", "روشنایی")); self.s = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 5, 100, 1); self.s.set_draw_value(True); self._lock = False; self.s.connect("value-changed", self.chg); self.root.pack_start(self.s, False, False, 0)
    def update(self):
        b = backlight()
        if not b: self.hidden = True; return
        self.hidden = False; self._lock = True; self.s.set_value(max(5, b[1] * 100 // max(1, b[2]))); self._lock = False
    def chg(self, s):
        if self._lock: return
        if shutil.which("brightnessctl"): subprocess.Popen(["brightnessctl", "set", "%d%%" % int(s.get_value())], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

class Media(Wd):
    every = 2
    def __init__(self):
        super().__init__(tr("Now playing", "در حال پخش")); self.l = label(""); self.root.pack_start(self.l, False, False, 0)
        r = Gtk.Box(spacing=6, homogeneous=True)
        for icon, cmd in (("media-skip-backward-symbolic", "previous"), ("media-playback-start-symbolic", "play-pause"), ("media-skip-forward-symbolic", "next")):
            b = Gtk.Button(); b.add(Gtk.Image.new_from_icon_name(icon, Gtk.IconSize.BUTTON)); b.connect("clicked", lambda _b, c=cmd: subprocess.Popen(["playerctl", c], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)); r.pack_start(b, True, True, 0)
        self.root.pack_start(r, False, False, 0); self._b = Bg(lambda: sh(["playerctl", "metadata", "--format", "{{artist}} - {{title}}"]).strip() if shutil.which("playerctl") else None, self.got)
    def got(self, r): self.l.set_text(r or tr("Nothing playing", "چیزی پخش نمی‌شود"))
    def update(self): self._b.go()

class RecentFiles(Wd):
    every = 30
    def __init__(self):
        super().__init__(tr("Recent files", "فایل‌های اخیر")); self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2); self.root.pack_start(self.box, False, False, 0)
    def update(self):
        for c in self.box.get_children(): self.box.remove(c)
        try: items = sorted(Gtk.RecentManager.get_default().get_items(), key=lambda i: -i.get_modified())[:5]
        except Exception: items = []
        for it in items:
            b = Gtk.Button(label=it.get_display_name()); b.set_relief(Gtk.ReliefStyle.NONE); b.get_child().set_xalign(0); b.get_child().set_ellipsize(3); b.connect("clicked", lambda _b, u=it.get_uri(): launch_app(["xdg-open", u])); self.box.pack_start(b, False, False, 0)
        if not items: self.box.pack_start(label(tr("Nothing yet", "هنوز چیزی نیست")), False, False, 0)
        self.box.show_all()

class Coin(Wd):
    every = 3600
    def __init__(self):
        super().__init__(tr("Coin and dice", "سکه و تاس")); self.l = label("", xalign=0.5, cls="lmg-wbig"); self.root.pack_start(self.l, False, False, 0)
        r = Gtk.Box(spacing=6, homogeneous=True)
        for txt, fn in ((tr("Coin", "سکه"), lambda: tr("Heads", "شیر") if random.random() < .5 else tr("Tails", "خط")), (tr("Dice", "تاس"), lambda: num(random.randint(1, 6))), ("1-100", lambda: num(random.randint(1, 100)))):
            b = Gtk.Button(label=txt); b.connect("clicked", lambda _b, f=fn: self.l.set_text(f())); r.pack_start(b, True, True, 0)
        self.root.pack_start(r, False, False, 0)

QUOTES = [("Simplicity is the ultimate sophistication.", "سادگی نهایت پیچیدگی است."), ("Well begun is half done.", "شروع خوب نیمی از کار است."), ("Make it work, make it right, make it fast.", "اول درست کار کن، بعد درست، بعد سریع."),
          ("Stay hungry, stay curious.", "کنجکاو بمان."), ("Small steps every day.", "هر روز یک گام کوچک."), ("Done is better than perfect.", "انجام‌شده بهتر از کامل است."), ("Take a short break and drink water.", "یک استراحت کوتاه کن و آب بنوش.")]

def tz_line(name, label_):
    try:
        import zoneinfo; return "%s  %s" % (label_.ljust(10)[:10], datetime.datetime.now(zoneinfo.ZoneInfo(name)).strftime("%H:%M"))
    except Exception: return ""

def progress(unit):
    n = datetime.datetime.now()
    if unit == "day": f = (n.hour * 3600 + n.minute * 60 + n.second) / 86400; return f, tr("Day", "روز") + " " + num("%d%%" % (f * 100))
    if unit == "week": f = (n.weekday() + n.hour / 24) / 7; return f, tr("Week", "هفته") + " " + num("%d%%" % (f * 100))
    if unit == "year": f = (n.timetuple().tm_yday - 1 + n.hour / 24) / (366 if (n.year % 4 == 0 and n.year % 100 != 0) or n.year % 400 == 0 else 365); return f, tr("Year", "سال") + " " + num("%d%%" % (f * 100))
    y, m, d = g2j(n.year, n.month, n.day); ln = 31 if m <= 6 else 30; f = (d - 1 + n.hour / 24) / ln; return f, tr("Persian month", "ماه شمسی") + " " + num("%d%%" % (f * 100))

def disk_bar(path):
    try: u = shutil.disk_usage(path)
    except OSError: return None
    return u.used / u.total, "%s / %s  (%d%%)" % (human(u.used), human(u.total), u.used * 100 // u.total)

def net_totals():
    c = psutil.net_io_counters(); return c.bytes_recv, c.bytes_sent

# ------------------------------------------------------------------ registry
REG = {}   # id -> dict(cat, en, fa, make)
def reg(id_, cat, en, fa, make): REG[id_] = {"cat": cat, "en": en, "fa": fa, "make": make}
CATS = [("system", "System", "سیستم"), ("storage", "Storage and network", "حافظه و شبکه"), ("time", "Time and date", "زمان و تاریخ"), ("tools", "Tools", "ابزارها"), ("media", "Sound and media", "صدا و رسانه"), ("fun", "Fun", "سرگرمی")]

def per_core():
    v = psutil.cpu_percent(percpu=True); return v

class Cores(Wd):
    def __init__(self):
        super().__init__(tr("CPU cores", "هسته‌های پردازنده")); self.bars = []; g = Gtk.Grid(column_spacing=4, row_spacing=4, column_homogeneous=True); self.root.pack_start(g, False, False, 0); self.g = g
        for i in range(min(16, psutil.cpu_count() or 1)):
            b = Gtk.ProgressBar(); b.set_show_text(False); b.set_size_request(10, 8); b.get_style_context().add_class("lmg-core"); g.attach(b, i % 4, i // 4, 1, 1); self.bars.append(b)
    def update(self):
        for b, v in zip(self.bars, per_core()): b.set_fraction(v / 100.0)

def proc_count(): return num("%d %s" % (len(psutil.pids()), tr("processes", "فرایند")))
def swap_bar():
    s = psutil.swap_memory(); return None if not s.total else (s.percent / 100, "%s / %s" % (human(s.used), human(s.total)))
def battery_bar():
    b = psutil.sensors_battery() if hasattr(psutil, "sensors_battery") else None
    return None if not b else (b.percent / 100, num("%d%%  %s" % (b.percent, tr("charging", "در حال شارژ") if b.power_plugged else tr("on battery", "روی باتری"))))
def fans_text():
    f = psutil.sensors_fans() if hasattr(psutil, "sensors_fans") else {}
    r = [("%s %d rpm" % (k, e[0].current)) for k, e in (f or {}).items() if e]
    return "\n".join(r[:3]) if r else None
def gpu_name():
    for ln in sh(["lspci"]).splitlines():
        if any(x in ln for x in ("VGA", "3D controller", "Display controller")): return ln.split(": ", 1)[-1][:60]
    return "-"
def wifi_text():
    o = sh(["nmcli", "-t", "-f", "ACTIVE,SSID,SIGNAL", "dev", "wifi"])
    for ln in o.splitlines():
        p = ln.split(":")
        if p and p[0] == "yes": return "%s  %s%%" % (p[1], p[2])
    return tr("Not on Wi-Fi", "به وای‌فای وصل نیست")
def kb_layout():
    m = re.search(r"layout:\s+(\S+)", sh(["setxkbmap", "-query"])); return m.group(1) if m else "-"
def locks():
    o = sh(["xset", "q"]); c = re.search(r"Caps Lock:\s+(\w+)", o); n = re.search(r"Num Lock:\s+(\w+)", o)
    return "Caps %s   Num %s" % (c.group(1) if c else "?", n.group(1) if n else "?")
def screen_res():
    try: g = Gdk.Display.get_default().get_primary_monitor().get_geometry(); return "%d × %d" % (g.width, g.height)
    except Exception: return "-"
def usb_count(): return num("%d %s" % (len([l for l in sh(["lsusb"]).splitlines() if "root hub" not in l]), tr("USB devices", "دستگاه USB")))
def bt_state():
    o = sh(["rfkill", "list", "bluetooth"]); return tr("Bluetooth: no adapter", "بلوتوث: آداپتور ندارد") if not o.strip() else (tr("Bluetooth: off", "بلوتوث: خاموش") if "Soft blocked: yes" in o else tr("Bluetooth: on", "بلوتوث: روشن"))
def ping_text():
    o = sh(["ping", "-c", "1", "-W", "1", "1.1.1.1"], timeout=3); m = re.search(r"time=([\d.]+)", o); return (num("%s ms" % m.group(1))) if m else tr("No internet", "اینترنت نیست")
def trash_text():
    d = os.path.expanduser("~/.local/share/Trash/files"); t_, n = dir_size(d); return num("%d %s  ·  %s" % (n, tr("items", "مورد"), human(t_)))
def downloads_text():
    d = os.path.expanduser("~/Downloads"); t_, n = dir_size(d); return num("%d %s  ·  %s" % (n, tr("files", "فایل"), human(t_)))
def load_text(): a = os.getloadavg(); return num("%.2f   %.2f   %.2f" % a)
def cpu_text():
    f = psutil.cpu_freq(); return num("%d MHz" % f.current) if f else "-"
def cpu_temp_text():
    t_ = cpu_temp(); return num("%.0f °C" % t_) if t_ is not None else tr("No sensor", "حسگر ندارد")
def disk_io_text():
    d = psutil.disk_io_counters(); return "↓ %s   ↑ %s" % (speed(rate("dr", d.read_bytes)), speed(rate("dw", d.write_bytes))) if d else "-"
def net_text():
    r, s = net_totals(); return "↓ %s   ↑ %s" % (speed(rate("nr", r)), speed(rate("ns", s)))
def net_graph():
    r, s = net_totals(); d = rate("ngr", r); u = rate("ngs", s); _prev.setdefault("nmax", 100000.0); _prev["nmax"] = max(100000.0, d * 1.1, _prev["nmax"] * 0.99); return d / _prev["nmax"], "↓ %s   ↑ %s" % (speed(d), speed(u))
def cpu_graph(): c = psutil.cpu_percent(interval=None); return c / 100.0, "%s  %s" % (t("cpu_use"), num("%.0f%%" % c))
def ram_graph(): m = psutil.virtual_memory(); return m.percent / 100.0, "%s  %s / %s  (%s)" % (t("ram_use"), human(m.total - m.available), human(m.total), num("%.0f%%" % m.percent))
def quote(): q = QUOTES[datetime.date.today().toordinal() % len(QUOTES)]; return tr(*q)
def hostuser(): return "%s@%s" % (os.environ.get("USER", "user"), platform.node())
def mounts_text():
    out = []
    for p in psutil.disk_partitions():
        if p.fstype in ("squashfs", "tmpfs", "overlay", "devtmpfs") or p.mountpoint.startswith(("/boot", "/snap", "/run")): continue
        try: u = psutil.disk_usage(p.mountpoint); out.append("%s  %s%%" % (p.mountpoint[:18], num(u.percent)))
        except Exception: pass
    return "\n".join(out[:4]) or "-"

def power_widget():
    w = Wd(); box = Gtk.Box(spacing=8, homogeneous=True); w.root.pack_start(box, False, False, 0)   # always one row: logout, restart, shut down
    for label_, icon, mode in ((t("logout"), "system-log-out-symbolic", "logout"), (t("restart"), "system-reboot-symbolic", "restart"), (t("shutdown"), "system-shutdown-symbolic", "shutdown")):
        b = Gtk.Button(); b.get_style_context().add_class("lmg-power"); b.set_tooltip_text(label_); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        v.pack_start(Gtk.Image.new_from_icon_name(icon, Gtk.IconSize.LARGE_TOOLBAR), False, False, 0); sl = Gtk.Label(label=label_); sl.get_style_context().add_class("lmg-plabel"); sl.set_justify(Gtk.Justification.CENTER); v.pack_start(sl, False, False, 0); b.add(v)
        b.connect("clicked", lambda _b, m=mode: spawn(["lmg-power", m])); box.pack_start(b, True, True, 0)
    return w

def quick_apps_widget():
    w = Wd(); s = load_settings()
    for label_, cmd, icon in s.get("quick_apps", [])[:6]:
        b = Gtk.Button(); b.get_style_context().add_class("lmg-sbtn"); h = Gtk.Box(spacing=12); h.pack_start(Gtk.Image.new_from_icon_name(icon, Gtk.IconSize.LARGE_TOOLBAR), False, False, 0)
        l = Gtk.Label(label=label_, xalign=0); l.set_ellipsize(3); h.pack_start(l, True, True, 0); b.add(h); b.connect("clicked", lambda _b, c=cmd: launch_app(c.split())); w.root.pack_start(b, False, False, 0)
    return w

# system
reg("cpu_graph", "system", "CPU usage graph", "نمودار مصرف پردازنده", lambda: GraphW(None, cpu_graph, _T((0.12, 0.56, 1.0))))
reg("ram_graph", "system", "RAM usage graph", "نمودار مصرف رم", lambda: GraphW(None, ram_graph, _T((0.0, 0.82, 1.0))))
reg("cpu_cores", "system", "CPU cores", "هسته‌های پردازنده", Cores)
reg("cpu_freq", "system", "CPU speed", "سرعت پردازنده", lambda: TextW(tr("CPU speed", "سرعت پردازنده"), cpu_text, 2))
reg("cpu_temp", "system", "CPU temperature", "دمای پردازنده", lambda: TextW(tr("CPU temperature", "دمای پردازنده"), cpu_temp_text, 3, True))
reg("swap", "system", "Swap memory", "حافظه swap", lambda: BarW(tr("Swap", "swap"), swap_bar))
reg("load", "system", "System load", "بار سیستم", lambda: TextW(tr("Load (1/5/15 min)", "بار سیستم (۱/۵/۱۵ دقیقه)"), load_text, 5))
reg("procs", "system", "Process count", "تعداد فرایندها", lambda: TextW(tr("Processes", "فرایندها"), proc_count, 5, True))
reg("top_cpu", "system", "Busiest programs (CPU)", "پرمصرف‌ترین برنامه‌ها (پردازنده)", lambda: ListW(tr("Top CPU", "بیشترین پردازنده"), lambda: top_procs("cpu")))
reg("top_ram", "system", "Busiest programs (RAM)", "پرمصرف‌ترین برنامه‌ها (رم)", lambda: ListW(tr("Top RAM", "بیشترین رم"), lambda: top_procs("ram")))
reg("battery", "system", "Battery", "باتری", lambda: BarW(tr("Battery", "باتری"), battery_bar, 10))
reg("fans", "system", "Fan speed", "سرعت فن", lambda: TextW(tr("Fans", "فن‌ها"), lambda: fans_text() or "-", 5))
reg("gpu_name", "system", "Graphics card", "کارت گرافیک", lambda: TextW(tr("Graphics", "گرافیک"), gpu_name, 3600, bg=True))
reg("kernel", "system", "Kernel and system", "هسته و سیستم", lambda: TextW("LMG OS", lambda: "LMG OS %s\nLinux %s" % (VERSION, platform.release()), 3600))
reg("hostuser", "system", "User and computer name", "نام کاربر و رایانه", lambda: TextW(tr("You", "شما"), hostuser, 3600))
reg("resolution", "system", "Screen size", "اندازه صفحه", lambda: TextW(tr("Screen", "صفحه"), screen_res, 60))
reg("uptime", "system", "Uptime", "مدت روشن بودن", lambda: TextW(tr("Uptime", "مدت روشن بودن"), uptime_text, 20, True))
reg("usb_count", "system", "USB devices", "دستگاه‌های USB", lambda: TextW("USB", usb_count, 15, bg=True))
reg("bluetooth", "system", "Bluetooth", "بلوتوث", lambda: TextW(None, bt_state, 15, bg=True))
reg("kb_layout", "system", "Keyboard language", "زبان کیبورد", lambda: TextW(tr("Keyboard", "کیبورد"), kb_layout, 2, True, bg=True))
reg("locks", "system", "Caps / Num Lock", "Caps / Num Lock", lambda: TextW(None, locks, 2, bg=True))
# storage and network
reg("disk_root", "storage", "System disk", "دیسک سیستم", lambda: BarW(tr("System disk", "دیسک سیستم"), lambda: disk_bar("/"), 20))
reg("disk_home", "storage", "Home folder disk", "دیسک پوشه خانگی", lambda: BarW(tr("Home disk", "دیسک خانگی"), lambda: disk_bar(os.path.expanduser("~")), 20))
reg("disks", "storage", "All disks", "همه دیسک‌ها", lambda: TextW(tr("Disks", "دیسک‌ها"), mounts_text, 30))
reg("disk_io", "storage", "Disk speed", "سرعت دیسک", lambda: TextW(tr("Disk read / write", "خواندن / نوشتن دیسک"), disk_io_text, 1))
reg("net_speed", "storage", "Network speed", "سرعت شبکه", lambda: TextW(tr("Network", "شبکه"), net_text, 1, True))
reg("net_graph", "storage", "Network graph", "نمودار شبکه", lambda: GraphW(tr("Network", "شبکه"), net_graph, (0.2, 0.9, 0.5)))
reg("net_ip", "storage", "IP address", "آدرس IP", lambda: TextW("IP", local_ip, 10))
reg("wifi", "storage", "Wi-Fi", "وای‌فای", lambda: TextW("Wi-Fi", wifi_text, 10, bg=True))
reg("ping", "storage", "Internet delay (ping)", "تأخیر اینترنت (پینگ)", lambda: TextW(tr("Ping", "پینگ"), ping_text, 10, True, bg=True))
reg("trash", "storage", "Trash", "سطل زباله", lambda: TextW(tr("Trash", "سطل زباله"), trash_text, 30, bg=True))
reg("downloads", "storage", "Downloads folder", "پوشه دانلودها", lambda: TextW(tr("Downloads", "دانلودها"), downloads_text, 60, bg=True))
reg("recent", "storage", "Recent files", "فایل‌های اخیر", RecentFiles)
# time
reg("clock", "time", "Digital clock", "ساعت دیجیتال", ClockDigital)
reg("clock_analog", "time", "Analog clock", "ساعت عقربه‌ای", ClockAnalog)
reg("date_jalali", "time", "Persian date", "تاریخ شمسی", lambda: TextW(tr("Persian date", "تاریخ شمسی"), lambda: ClockDigital.jalali_line(datetime.datetime.now()), 30, True))
reg("date_greg", "time", "Gregorian date", "تاریخ میلادی", lambda: TextW(tr("Date", "تاریخ میلادی"), lambda: num(datetime.date.today().strftime("%A, %d %B %Y")), 30, True))
reg("calendar", "time", "Calendar", "تقویم", Calendar)
reg("day_progress", "time", "Day progress", "پیشرفت روز", lambda: BarW(None, lambda: progress("day"), 30))
reg("week_progress", "time", "Week progress", "پیشرفت هفته", lambda: BarW(None, lambda: progress("week"), 60))
reg("month_progress", "time", "Persian month progress", "پیشرفت ماه شمسی", lambda: BarW(None, lambda: progress("jmonth"), 60))
reg("year_progress", "time", "Year progress", "پیشرفت سال", lambda: BarW(None, lambda: progress("year"), 60))
reg("world", "time", "World clocks", "ساعت جهانی", lambda: ListW(tr("World time", "ساعت جهانی"), lambda: [tz_line("Asia/Tehran", "Tehran"), tz_line("UTC", "UTC"), tz_line("Europe/London", "London"), tz_line("America/New_York", "New York"), tz_line("Asia/Tokyo", "Tokyo")], 5, 20))
reg("stopwatch", "time", "Stopwatch", "کرنومتر", Stopwatch)
reg("timer", "time", "Timer", "تایمر", lambda: Countdown(None, 5))
reg("pomodoro", "time", "Pomodoro (25 min focus)", "پومودورو (۲۵ دقیقه تمرکز)", lambda: Countdown(tr("Focus (Pomodoro)", "تمرکز (پومودورو)"), 25))
reg("rest_timer", "time", "Break reminder (20 min)", "یادآور استراحت (۲۰ دقیقه)", lambda: Countdown(tr("Eye break", "استراحت چشم"), 20))
# tools
reg("quick_apps", "tools", "Quick apps", "برنامه‌های سریع", quick_apps_widget)
reg("power", "tools", "Log out / Restart / Shut down", "خروج / ری‌استارت / خاموش", power_widget)
reg("notes", "tools", "Notes", "یادداشت", Notes)
reg("todo", "tools", "To-do list", "فهرست کارها", Todo)
reg("calc", "tools", "Calculator", "ماشین‌حساب", Calc)
reg("search", "tools", "Find an app", "جستجوی برنامه", Search)
reg("clipboard", "tools", "Clipboard history", "تاریخچه کلیپ‌بورد", Clipboard)
reg("shortcuts", "tools", "Shortcuts (Settings, Customize, Files, Terminal)", "میانبرها (تنظیمات، شخصی‌سازی، فایل‌ها، ترمینال)", lambda: ButtonsW(tr("Shortcuts", "میانبرها"), [(t("sb_settings"), "preferences-system-symbolic", ["lmg-control-panel", "settings"]), (tr("Customize", "شخصی‌سازی"), "applications-graphics-symbolic", ["lmg-customize"]), (tr("Files", "فایل‌ها"), "folder-symbolic", ["thunar"]), (tr("Terminal", "ترمینال"), "utilities-terminal-symbolic", ["xfce4-terminal"])]))
reg("screenshot", "tools", "Screenshot and lock", "اسکرین‌شات و قفل", lambda: ButtonsW(None, [(tr("Screenshot", "اسکرین‌شات"), "camera-photo-symbolic", ["lmg-shot"]), (tr("Lock", "قفل"), "system-lock-screen-symbolic", ["lmg-lock"])]))
reg("game_center", "tools", "LMG Game Center", "LMG Game Center", lambda: ButtonsW(None, [("Game Center", "input-gaming-symbolic", ["lmg-game-center"])]))
reg("control_panel", "tools", "Control Panel", "کنترل پنل", lambda: ButtonsW(None, [(tr("Control Panel", "کنترل پنل"), "preferences-system-symbolic", ["lmg-control-panel"]), (tr("Accounts", "حساب‌ها"), "system-users-symbolic", ["lmg-control-panel", "accounts"]), ("LMG Driver", "application-x-firmware-symbolic", ["lmg-control-panel", "drivers"])]))
# media
reg("volume", "media", "Volume", "صدا", VolumeW)
reg("mute", "media", "Mute button", "دکمه بی‌صدا", lambda: ButtonsW(None, [(tr("Mute / unmute", "بی‌صدا / صدا"), "audio-volume-muted-symbolic", lambda: subprocess.Popen(["pactl", "set-sink-mute", "@DEFAULT_SINK@", "toggle"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))]))
reg("brightness", "media", "Screen brightness", "روشنایی صفحه", BrightnessW)
reg("media", "media", "Now playing (music / video)", "در حال پخش (موسیقی / ویدیو)", Media)
# fun
reg("coin", "fun", "Coin, dice and random number", "سکه، تاس و عدد تصادفی", Coin)
reg("quote", "fun", "Thought of the day", "جملهٔ امروز", lambda: TextW(tr("Today", "امروز"), quote, 3600))

DEFAULT_IDS = ["quick_apps", "cpu_graph", "ram_graph", "power"]
