#!/usr/bin/python3
"""LMG Game Center: your games in one place (found automatically or added by hand), a profile for each game, one-click boosted launch with
the turbo animation, a catalogue of popular games, and the gaming settings (FPS counter, Windows gaming support)."""
import os, subprocess, sys, threading
_D = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [_D, os.path.join(_D, "modules")]
from lmgcommon import *
from modules.settings_more import L, group, sw_row, combo_row, note, title
import game_library as G

CSS = b"""
.gc-win, .gc-win viewport, .gc-win scrolledwindow { background-color: #080a1a; background-image: none; }
.gc-win label { color: #e6e9ff; }
.gc-win .lmg-side { background-image: linear-gradient(180deg, #120a35, #07142e); border-right: 1px solid rgba(120,90,255,0.55); }
.gc-win button.lmg-nav { color: #cfd4ff; background: transparent; border: 1px solid transparent; background-image: none; }
.gc-win button.lmg-nav:hover { background-color: rgba(110,80,255,0.22); border-color: rgba(120,90,255,0.5); }
.gc-win button.lmg-nav.active { background-image: linear-gradient(90deg, rgba(123,60,255,0.7), rgba(0,200,255,0.25)); border-color: rgba(0,200,255,0.7); box-shadow: inset 3px 0 0 #00c8ff, 0 0 14px rgba(0,200,255,0.35); color: #fff; }
.gc-win .lmg-brand { background-image: linear-gradient(135deg, rgba(123,60,255,0.45), rgba(0,200,255,0.08)); border-bottom: 1px solid rgba(120,90,255,0.55); }
.gc-win .lmg-brand-sub { color: #7fe3ff; }
.gc-win .lmg-banner { border-color: rgba(120,90,255,0.6); box-shadow: 0 0 18px rgba(80,60,255,0.35); }
.gc-win button:not(.lmg-nav) { background-image: linear-gradient(180deg, #1c1f4d, #12153a); color: #e6e9ff; border: 1px solid rgba(120,90,255,0.5); border-radius: 9px; }
.gc-win button:hover { border-color: #00c8ff; box-shadow: 0 0 10px rgba(0,200,255,0.45); }
.gc-win entry, .gc-win combobox button { background: #10132e; color: #fff; border: 1px solid rgba(120,90,255,0.5); border-radius: 8px; }
.gc-hero { background-image: linear-gradient(135deg, #2a0f6b, #0a3b7a 60%, #0a1f4d); border: 1px solid rgba(0,200,255,0.55); box-shadow: 0 0 18px rgba(80,60,255,0.45); border-radius: 16px; padding: 22px 28px; }
.gc-title { font-size: 22px; font-weight: 900; letter-spacing: 2px; color: #7fe3ff; text-shadow: 0 0 10px rgba(0,200,255,0.9); }
.gc-big { font-size: 34px; font-weight: 900; letter-spacing: 4px; color: #fff; text-shadow: 0 0 6px #00c8ff, 0 0 18px #7b3cff; }
.gc-cover { border-radius: 10px; border: 1px solid rgba(255,255,255,0.18); }
.gc-c0 { background-image: linear-gradient(135deg, #ff2d75, #7b1fa2); } .gc-c1 { background-image: linear-gradient(135deg, #00e5ff, #2962ff); }
.gc-c2 { background-image: linear-gradient(135deg, #ffb300, #ff3d00); } .gc-c3 { background-image: linear-gradient(135deg, #00e676, #00838f); }
.gc-c4 { background-image: linear-gradient(135deg, #b388ff, #304ffe); } .gc-c5 { background-image: linear-gradient(135deg, #ff6e40, #c51162); }
.gc-c6 { background-image: linear-gradient(135deg, #18ffff, #6200ea); } .gc-c7 { background-image: linear-gradient(135deg, #eeff41, #00c853); }
.gc-mono { font-size: 38px; font-weight: 900; color: #fff; text-shadow: 0 2px 10px rgba(0,0,0,0.65), 0 0 14px rgba(255,255,255,0.5); }
.gc-gname { font-weight: 800; color: #fff; font-size: 14px; }
.gc-kind { font-size: 10px; letter-spacing: 2px; color: #7fe3ff; }
.gc-tile { background-image: linear-gradient(160deg, rgba(60,40,160,0.55), rgba(8,20,60,0.85)); border: 1px solid rgba(140,110,255,0.55); border-radius: 14px; padding: 12px; }
.gc-tile:hover { border-color: #00c8ff; box-shadow: 0 0 16px rgba(0,200,255,0.6); }
.gc-win button.gc-play { background-image: linear-gradient(90deg, #7b3cff, #00c8ff); color: #fff; font-weight: 900; letter-spacing: 1px; border: none; padding: 6px 20px; box-shadow: 0 0 10px rgba(0,200,255,0.5); }
"""

def hud_apply(s):
    try:
        import lmg_hud; lmg_hud.write_config(dict(lmg_hud.settings(), **{k: bool(s.get(k, True)) for k in ("gaming_hud_temp", "gaming_hud_usage", "gaming_hud_ram")}))
    except Exception: pass

class Library(PageBase):
    def __init__(self, win=None):
        super().__init__(win); self.d = G.load()
        hero = Gtk.Box(spacing=20); hero.get_style_context().add_class("gc-hero"); hero.set_border_width(10)
        hero.pack_start(Gtk.Image.new_from_icon_name("lmg-game-center", Gtk.IconSize.DIALOG), False, False, 0); (hero.get_children()[0]).set_pixel_size(96)
        ht = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, valign=Gtk.Align.CENTER); hero.pack_start(ht, True, True, 0)
        h = Gtk.Label(label="LMG GAME CENTER", xalign=0); h.get_style_context().add_class("gc-big"); ht.pack_start(h, False, False, 0)
        ht.pack_start(Gtk.Label(label=L("Pick a game and press PLAY: the game starts, and a few seconds later the computer is really boosted.", "یک بازی انتخاب کنید و PLAY بزنید: بازی شروع می‌شود و چند ثانیه بعد رایانه واقعاً تقویت می‌شود."), xalign=0, wrap=True), False, False, 0)
        self.box.pack_start(hero, False, False, 0)
        bar = Gtk.Box(spacing=8)
        for lab, cb in ((L("Find my games", "پیدا کردن بازی‌ها"), self.scan), (L("Add a game…", "افزودن بازی…"), self.add_manual)):
            b = Gtk.Button(label=lab); b.connect("clicked", cb); bar.pack_start(b, False, False, 0)
        self.msg = Gtk.Label(label="", xalign=0); bar.pack_start(self.msg, True, True, 6); self.box.pack_start(bar, False, False, 0)
        self.grid = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, max_children_per_line=6, column_spacing=16, row_spacing=16, homogeneous=True)
        self.box.pack_start(self.grid, False, False, 0)
        self.render(); GLib.idle_add(self.scan)

    def render(self):
        for c in self.grid.get_children(): self.grid.remove(c)
        if not self.d["games"]:
            em = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8); em.get_style_context().add_class("lmg-card"); em.set_border_width(18)
            ic = Gtk.Image.new_from_icon_name("input-gaming-symbolic", Gtk.IconSize.DIALOG); ic.set_pixel_size(56); ic.get_style_context().add_class("lmg-ghost"); em.pack_start(ic, False, False, 0)
            tt = Gtk.Label(label=L("Your game library is empty", "کتابخانهٔ بازی خالی است")); tt.get_style_context().add_class("lmg-sec-t"); em.pack_start(tt, False, False, 0)
            sb = Gtk.Label(label=L("Press “Find my games” to look for Steam, Linux and Windows games, or add one by hand.", "«پیدا کردن بازی‌ها» را بزنید تا بازی‌های Steam، لینوکس و ویندوز پیدا شوند، یا دستی اضافه کنید."), wrap=True, justify=Gtk.Justification.CENTER); sb.get_style_context().add_class("lmg-sub"); em.pack_start(sb, False, False, 0)
            self.grid.set_max_children_per_line(1); self.grid.add(em)
        else: self.grid.set_max_children_per_line(6)
        for g in sorted(self.d["games"], key=lambda x: x["name"].lower()):
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6); v.get_style_context().add_class("gc-tile")
            cv = Gtk.Box(); cv.set_size_request(-1, 120); cv.get_style_context().add_class("gc-cover"); cv.get_style_context().add_class("gc-c%d" % (sum(map(ord, g["name"])) % 8))
            mono = "".join(w[0] for w in g["name"].replace("-", " ").split()[:2]).upper() or "?"
            ml = Gtk.Label(label=mono); ml.get_style_context().add_class("gc-mono"); cv.set_center_widget(ml); v.pack_start(cv, False, False, 0)
            nl = Gtk.Label(label=g["name"], wrap=True, justify=Gtk.Justification.CENTER, max_width_chars=18); nl.get_style_context().add_class("gc-gname"); v.pack_start(nl, False, False, 0)
            kl = Gtk.Label(label={"steam": "STEAM", "exe": "WINDOWS", "desktop": "LINUX", "native": "LINUX"}[g["kind"]]); kl.get_style_context().add_class("gc-kind"); v.pack_start(kl, False, False, 0)
            r = Gtk.Box(spacing=6, halign=Gtk.Align.CENTER)
            p = Gtk.Button(label="PLAY"); p.get_style_context().add_class("gc-play"); p.connect("clicked", lambda _b, g=g: self.play(g)); r.pack_start(p, False, False, 0)
            o = Gtk.Button(label="⚙"); o.connect("clicked", lambda _b, g=g: self.options(g)); r.pack_start(o, False, False, 0); v.pack_start(r, False, False, 0)
            self.grid.add(v)
        self.grid.show_all()

    def scan(self, *_):
        self.msg.set_text(L("Looking for games…", "در حال جستجوی بازی‌ها…"))
        def work():
            f = G.detect_all()
            def done():
                n = G.sync(self.d, f); G.save(self.d); self.render()
                self.msg.set_text(L("%d new game(s) found" % n, "%d بازی تازه پیدا شد" % n) if n else L("Your list is up to date", "فهرست شما به‌روز است")); return False
            GLib.idle_add(done)
        threading.Thread(target=work, daemon=True).start()

    def add_manual(self, *_):
        d = Gtk.FileChooserNative(title=L("Choose the game's program", "برنامهٔ بازی را انتخاب کنید"), action=Gtk.FileChooserAction.OPEN, transient_for=self.get_toplevel())
        if d.run() == Gtk.ResponseType.ACCEPT:
            p = d.get_filename(); g = G.make_game(G.kind_of_path(p), G.name_from_path(p), p)
            self.msg.set_text(L("Added", "اضافه شد") if G.add(self.d, g) else L("Already in the list", "قبلاً در فهرست است")); G.save(self.d); self.render()

    def play(self, g):
        self.msg.set_text(L("Starting %s…" % g["name"], "در حال اجرای %s…" % g["name"])); spawn(["lmg-game-launch", g["id"]])

    def options(self, g):
        p = G.profile(g); dlg = Gtk.Dialog(title=g["name"], transient_for=self.get_toplevel(), modal=True); dlg.add_button(L("Close", "بستن"), Gtk.ResponseType.CLOSE)
        b = dlg.get_content_area(); b.set_spacing(8); b.set_border_width(14)
        def setp(k, v): g.setdefault("profile", {})[k] = v; G.save(self.d)
        b.pack_start(sw_row(L("Boost the computer when playing", "تقویت رایانه هنگام بازی"), p["boost"], lambda v: setp("boost", v)), False, False, 0)
        b.pack_start(sw_row(L("Show the launch animation", "نمایش انیمیشن شروع"), p["animation"], lambda v: setp("animation", v)), False, False, 0)
        b.pack_start(combo_row(L("FPS counter", "نمایشگر FPS"), (("auto", L("Follow the global switch", "طبق تنظیم کلی")), ("on", L("Always on", "همیشه روشن")), ("off", L("Off", "خاموش"))),
                               "auto" if p["fps"] is None else "on" if p["fps"] else "off", lambda v: setp("fps", {"auto": None, "on": True, "off": False}[v])), False, False, 0)
        b.pack_start(sw_row(L("Use GameMode (Linux games)", "استفاده از GameMode (بازی‌های لینوکس)"), p["gamemode"], lambda v: setp("gamemode", v)), False, False, 0)
        for key, lab in (("args", L("Extra launch arguments", "آرگومان‌های اضافه")), ("env", L("Extra environment (A=1 B=2)", "متغیرهای محیطی (A=1 B=2)"))):
            e = Gtk.Entry(text=p[key], placeholder_text=lab); e.connect("changed", lambda w, k=key: setp(k, w.get_text())); b.pack_start(Gtk.Label(label=lab, xalign=0), False, False, 0); b.pack_start(e, False, False, 0)
        if g["kind"] == "steam":
            b.pack_start(note(L("For the FPS counter inside Steam games, also set the game's Launch Options to:  mangohud %command%", "برای نمایش FPS در بازی‌های Steam، در Launch Options بازی بنویسید:  mangohud %command%")), False, False, 0)
        rm = Gtk.Button(label=L("Remove from the list", "حذف از فهرست")); rm.get_style_context().add_class("destructive-action")
        rm.connect("clicked", lambda *_: (G.remove(self.d, g["id"]), G.save(self.d), self.render(), dlg.destroy())); b.pack_start(rm, False, False, 0)
        dlg.show_all(); dlg.run(); dlg.destroy()

class Catalog(PageBase):
    def __init__(self, win=None):
        super().__init__(win); self.box.pack_start(heading(L("Popular games", "بازی‌های محبوب"), L("Ideas for what to play. Steam games open their store page (or install through Steam if it is installed). Not every game runs on Linux — check ProtonDB.", "ایده برای بازی کردن. بازی‌های Steam صفحهٔ فروشگاه را باز می‌کنند (یا با Steam نصب می‌شوند). همهٔ بازی‌ها روی لینوکس اجرا نمی‌شوند — ProtonDB را ببینید.")), False, False, 0)
        self.search = Gtk.SearchEntry(placeholder_text=L("Search…", "جستجو…")); self.search.connect("search-changed", lambda *_: self.fill()); self.box.pack_start(self.search, False, False, 0)
        self.list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6); self.box.pack_start(card(self.list), False, False, 0); self.fill()
    def fill(self):
        for c in self.list.get_children(): self.list.remove(c)
        q = self.search.get_text().lower().strip(); names = [g["name"] for g in G.load()["games"]]
        for e in G.catalog(names):
            if q and q not in (e["name"] + " " + e["genre"]).lower(): continue
            h = Gtk.Box(spacing=10); h.pack_start(Gtk.Label(label=e["name"], xalign=0), True, True, 0); h.pack_start(Gtk.Label(label=e["genre"]), False, False, 8)
            if e["installed"]: h.pack_end(Gtk.Label(label="✔ " + L("in your library", "در کتابخانه")), False, False, 0)
            elif e["apt"]:
                b = Gtk.Button(label=L("Install", "نصب")); b.connect("clicked", lambda _b, a=e["apt"]: spawn(["xfce4-terminal", "-e", "sudo apt install %s" % a])); h.pack_end(b, False, False, 0)
            elif e["appid"]:
                b = Gtk.Button(label=L("Get on Steam", "دریافت از Steam")); b.connect("clicked", lambda _b, a=e["appid"]: spawn(["steam", "steam://install/%d" % a] if shutil_which("steam") else ["xdg-open", G.STEAM_STORE % a])); h.pack_end(b, False, False, 0)
            self.list.pack_start(h, False, False, 0)
        self.list.show_all()

def shutil_which(x):
    import shutil; return shutil.which(x)

class Settings(PageBase):
    def __init__(self, win=None):
        super().__init__(win); self.s = load_settings()
        self.box.pack_start(heading(L("Game settings", "تنظیمات بازی"), None), False, False, 0)
        def sset(k, v):
            self.s[k] = v; save_settings(self.s); hud_apply(self.s)
        self.box.pack_start(group(L("Game Center", "مرکز بازی"), sw_row(L("Play the intro animation when the app opens", "پخش انیمیشن ورود هنگام باز شدن برنامه"), self.s.get("gc_intro", True), lambda v: sset("gc_intro", v))), False, False, 0)
        self.box.pack_start(group(L("FPS counter", "نمایشگر FPS"),
            sw_row(L("Show FPS while playing", "نمایش FPS هنگام بازی"), self.s.get("gaming_fps", False), lambda v: sset("gaming_fps", v)),
            sw_row(L("Temperatures (CPU and graphics card)", "دمای پردازنده و کارت گرافیک"), self.s.get("gaming_hud_temp", True), lambda v: sset("gaming_hud_temp", v)),
            sw_row(L("CPU and graphics card usage", "میزان استفاده از پردازنده و گرافیک"), self.s.get("gaming_hud_usage", True), lambda v: sset("gaming_hud_usage", v)),
            sw_row(L("Memory use", "مصرف حافظه"), self.s.get("gaming_hud_ram", True), lambda v: sset("gaming_hud_ram", v))), False, False, 0)
        try:
            import lmg_hud
            if not lmg_hud.available(): self.box.pack_start(note(L("MangoHud is not installed yet — a simple FPS counter is used until you install it below.", "MangoHud هنوز نصب نیست — تا نصب آن از پایین، یک شمارندهٔ ساده استفاده می‌شود.")), False, False, 0)
        except Exception: pass
        from driverui import DriverCard
        self.wg = DriverCard("gaming", "Windows Gaming", L("Graphics libraries, Wine for 32-bit games, GameMode and the FPS counter.", "کتابخانه‌های گرافیکی، Wine برای بازی‌های ۳۲ بیتی، GameMode و نمایشگر FPS."))
        self.box.pack_start(self.wg, False, False, 0)
    def on_show(self): self.wg.start()
    def on_hide(self): self.wg.stop()

PAGES = [("lib", "input-gaming-symbolic", L("My games", "بازی‌های من"), Library), ("cat", "view-grid-symbolic", L("Popular games", "بازی‌های محبوب"), Catalog), ("set", "preferences-system-symbolic", L("Settings", "تنظیمات"), Settings)]

GC_COL = {"lib": "purple", "cat": "purple", "set": "purple"}

class Intro(Gtk.DrawingArea):
    """The LMG Game Center intro (gc_anim.draw) played full window when the app opens; click or press a key to skip."""
    def __init__(self, on_done):
        super().__init__(); self.on_done = on_done; self.t0 = None; self.tid = 0; self.endtid = 0; self.pl = None; self.finished = False; self.surf = None
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK); self.connect("button-press-event", lambda *_: self.end()); self.connect("draw", self.on_draw)
    def play(self):
        import time, gc_anim; self.t0 = time.monotonic(); self.tid = GLib.timeout_add(40, lambda: (self.queue_draw(), not self.finished)[1])
        self.endtid = GLib.timeout_add(int((gc_anim.DURATION + 0.3) * 1000), lambda: (self.end(), False)[1])     # ends by itself, whatever the drawing speed
    def end(self):
        if not self.finished:
            self.finished = True
            if self.tid: GLib.source_remove(self.tid); self.tid = 0
            self.on_done()
    def on_draw(self, w, cr):
        import time, cairo, gc_anim, gc_frames
        if self.pl is None: self.pl = gc_frames.Player("intro")
        if self.pl.ok():
            if self.t0 is None: self.t0 = time.monotonic()
            a = self.get_allocation(); cr.set_source_rgb(0.02, 0.03, 0.09); cr.paint(); self.pl.paint(cr, time.monotonic() - self.t0, a.width, a.height, "cover"); return False
        if self.t0 is None: self.t0 = time.monotonic()
        t = time.monotonic() - self.t0; a = self.get_allocation(); k = min(1.0, 800.0 / max(1, a.width)); W, H = max(1, int(a.width * k)), max(1, int(a.height * k))
        if self.surf is None or self.surf.get_width() != W or self.surf.get_height() != H: self.surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
        c = cairo.Context(self.surf); c.set_source_rgb(0.02, 0.03, 0.09); c.paint()
        gc_anim.draw(c, W, H, t, True, None)
        cr.save(); cr.scale(1 / k, 1 / k); cr.set_source_surface(self.surf, 0, 0); cr.paint(); cr.restore()
        return False

class Win(Gtk.Window):
    def __init__(self):
        super().__init__(title="LMG Game Center"); self.set_default_size(1100, 720); self.maximize(); self.set_icon_name("lmg-game-center"); self.get_style_context().add_class("gc-win")
        self.root = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=450); self.add(self.root)
        paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL); self.root.add_named(paned, "main")
        import lmgui
        self.nav = lmgui.NavList(self.show); self.btns = self.nav.items
        side, _s = lmgui.sidebar("GAME CENTER", L("Play, boost, enjoy", "بازی، بوست، لذت"), self.nav, None, footer="LMG OS " + VERSION, icon_name="lmg-game-center")
        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=150); self.pages = {}; self.btns = {}; self.cls = {}   # pages are built when first opened (less memory)
        for key, icon, lab, cls in PAGES:
            self.nav.item(key, icon, lab, GC_COL.get(key, "purple")); self.cls[key] = cls
        paned.pack1(side, False, False); paned.pack2(self.stack, True, False); paned.set_position(250)
        self.intro = None
        if load_settings().get("gc_intro", True):
            self.intro = Intro(self.intro_done); self.root.add_named(self.intro, "intro")
            self.connect("key-press-event", lambda *_: self.intro.end() if self.intro is not None and not self.intro.finished else False)
        self.show_all(); self.show("lib")
        if self.intro: self.root.set_transition_duration(0); self.root.set_visible_child_name("intro"); self.root.set_transition_duration(450); self.intro.play()
    def intro_done(self):
        self.root.set_visible_child_name("main")
        GLib.timeout_add(700, self.free_intro)          # after the cross-fade: give the animation's memory back
    def free_intro(self):
        if self.intro is not None:
            self.root.remove(self.intro); self.intro.surf = None; self.intro.destroy(); self.intro = None
            try:
                import gc_anim, gc, ctypes; gc_anim._LAYERS.clear(); gc.collect(); ctypes.CDLL("libc.so.6").malloc_trim(0)
            except Exception: pass
        return False

    def show(self, k):
        if k not in self.pages:
            p = self.cls[k](self)
            try:
                import lmgui; lab = [x[2] for x in PAGES if x[0] == k][0]; ic = [x[1] for x in PAGES if x[0] == k][0]
                if k != "lib": lmgui.decorate(p.box, lmgui.gl(k, ic), GC_COL.get(k, "purple"), lab)
            except Exception: pass
            p.show_all(); self.stack.add_named(p, k); self.pages[k] = p
        self.stack.set_visible_child_name(k)
        self.nav.active(k)
        for n, p in self.pages.items():
            f = getattr(p, "on_show" if n == k else "on_hide", None)
            if f: f()

def main():
    s = load_settings(); init_i18n(s); load_css()
    pr = Gtk.CssProvider(); pr.load_from_data(CSS); Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), pr, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)
    w = Win(); w.connect("destroy", Gtk.main_quit); Gtk.main()

if __name__ == "__main__": main()
