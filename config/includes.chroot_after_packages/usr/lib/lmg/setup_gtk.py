#!/usr/bin/python3
"""LMG OS installer window, native GTK edition (no web engine, so the online installer stays small).

It talks to the same local server (setup_server) that the old web pages used, so disks, partitions, network, install and
test mode behave exactly the same. Exit code 0 = finished (restart asked)."""
import re, json, os, signal, sys, threading, time, urllib.request, urllib.parse, math
sys.path.insert(0, "/usr/lib/lmg")
import gi
gi.require_version("Gtk", "3.0"); gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, Gdk, GLib, GdkPixbuf
import cairo
import setup_server

HERE = os.environ.get("LMG_SETUP_WEB", "/usr/share/lmg/setup-ui")
DEV = "--dev" in sys.argv or os.environ.get("LMG_SETUP_DEV") == "1"
MiB, GiB = 1048576, 1073741824
DATA = json.load(open(os.path.join(HERE, "strings.json"), encoding="utf-8"))
LANGS, T, LAYOUTS = DATA["LANGS"], DATA["T"], DATA["LAYOUTS"]
RTL = {"fa", "ar", "ur"}
ORDER = ["lang", "check", "net", "disk", "region", "user", "look", "sum", "ins"]
MOUNTS = ["", "/", "/home", "/boot", "/boot/efi", "swap"]

CSS = b"""
* { font-family: "Exo 2", "Vazirmatn", "Noto Sans", sans-serif; }
window, .root { background: #050912; color: #e8f1ff; }
label { color: #e8f1ff; }
.dim { color: #8fa6c8; }
.h1 { font-size: 40px; font-weight: 800; text-shadow: 0 0 26px rgba(31,143,255,.55); }
.sub { color: #8fa6c8; font-size: 17px; }
.card { background: rgba(14,24,48,.78); border: 1px solid rgba(80,150,255,.30); border-radius: 20px; }
.side { background: rgba(14,24,48,.80); border: 1px solid rgba(80,150,255,.30); border-radius: 26px; padding: 22px; }
.row { background: rgba(14,24,48,.78); border: 1px solid rgba(80,150,255,.28); border-radius: 18px; padding: 14px 18px; }
.rowt { font-size: 17px; font-weight: 700; }
.step { color: #8fa6c8; font-weight: 600; font-size: 15px; }
.step.on { color: #ffffff; }
.step.past { color: #e8f1ff; }
.dot { border: 2px solid rgba(80,150,255,.35); border-radius: 99px; min-width: 22px; min-height: 22px; font-size: 11px; color: #8fa6c8; }
.on .dot { background: linear-gradient(135deg,#1f8fff,#00d1ff); border-color: #00d1ff; color: #fff; box-shadow: 0 0 14px #00d1ff; }
.past .dot { background: #34e0a1; border-color: #34e0a1; color: #04251a; }
button.opt, button.mode, button.disk { background: rgba(14,24,48,.78); border: 1px solid rgba(80,150,255,.30); border-radius: 18px; padding: 14px 16px; box-shadow: none; transition: all 250ms; }
button.opt:hover, button.mode:hover, button.disk:hover { background: rgba(31,143,255,.16); }
button.opt.sel, button.mode.sel, button.disk.sel { border-color: #00d1ff; background: rgba(31,143,255,.28); box-shadow: 0 0 0 1px #00d1ff, 0 0 22px rgba(0,209,255,.45); }
button.btn { background-image: linear-gradient(135deg,#1f8fff,#00d1ff); color: #fff; border: 0; border-radius: 16px; padding: 12px 36px; font-weight: 700; font-size: 17px; box-shadow: 0 8px 26px rgba(31,143,255,.4); }
button.btn label { color: #fff; }
button.btn:hover { box-shadow: 0 12px 34px rgba(0,209,255,.55); }
button.btn.ghost { background-image: none; background: rgba(14,24,48,.78); border: 1px solid rgba(80,150,255,.30); box-shadow: none; }
button.btn.danger { background-image: linear-gradient(135deg,#d63a3a,#ff7a5b); }
button.btn:disabled { opacity: .35; }
button.small { background: rgba(255,255,255,.08); border: 0; border-radius: 9px; padding: 3px 10px; box-shadow: none; }
entry, combobox button { background: rgba(8,14,30,.8); color: #e8f1ff; border: 1px solid rgba(80,150,255,.30); border-radius: 14px; padding: 10px 14px; box-shadow: none; }
entry:focus { border-color: #00d1ff; box-shadow: 0 0 0 3px rgba(0,209,255,.22); }
entry.bad { border-color: #ff6b6b; }
.err { color: #ff6b6b; font-size: 13px; }
.warn { background: rgba(255,107,107,.13); border: 1px solid rgba(255,107,107,.5); border-radius: 16px; padding: 12px 16px; }
.warn label { color: #ffd0d0; }
.warnc { color: #ffc15b; }
.ok { color: #34e0a1; font-weight: 700; }
.bad { color: #ff6b6b; }
.big2 { font-size: 30px; font-weight: 800; color: #00d1ff; }
.tag { background: rgba(255,193,91,.18); color: #ffc15b; border: 1px solid rgba(255,193,91,.4); border-radius: 99px; padding: 1px 10px; font-size: 12px; font-weight: 700; }
switch { background: rgba(255,255,255,.16); border-radius: 30px; border: 0; min-width: 54px; min-height: 28px; }
switch:checked { background-image: linear-gradient(135deg,#1f8fff,#00d1ff); }
switch slider { background: #fff; border-radius: 99px; border: 0; min-width: 22px; min-height: 22px; margin: 3px; }
scale trough { background: rgba(255,255,255,.14); border-radius: 9px; min-height: 8px; }
scale highlight { background-image: linear-gradient(90deg,#1f8fff,#00d1ff); border-radius: 9px; }
scale slider { background: #fff; border-radius: 99px; min-width: 22px; min-height: 22px; border: 0; box-shadow: 0 0 12px #00d1ff; }
progressbar trough { background: rgba(255,255,255,.12); min-height: 6px; border-radius: 6px; }
progressbar progress { background-image: linear-gradient(90deg,#1f8fff,#00d1ff); min-height: 6px; border-radius: 6px; }
checkbutton check { background: rgba(8,14,30,.8); border: 2px solid rgba(80,150,255,.5); border-radius: 8px; min-width: 22px; min-height: 22px; }
checkbutton check:checked { background-image: linear-gradient(135deg,#1f8fff,#00d1ff); border-color: #00d1ff; color: #fff; }
textview, textview text { background: rgba(0,0,0,.45); color: #cfe2ff; font-family: monospace; }
scrolledwindow { background: transparent; }
separator { background: rgba(80,150,255,.2); }
"""


def fmt(b):
    if b >= 1024 * GiB: return "%.1f TB" % (b / GiB / 1024)
    if b >= 10 * GiB: return "%d GB" % round(b / GiB)
    if b >= GiB: return "%.1f GB" % (b / GiB)
    return "%d MB" % round(b / MiB)


class App:
    def __init__(self):
        self.srv = setup_server.Server()
        self.S = dict(langId="en", lang="en", locale="en_US", disk="", encrypt=False, luks_pass="", fullname="", username="", hostname="lmg-pc", password="", pw2="",
                      timezone="", layout="us", choices={"fancy_animations": True, "sidebar_pinned": False, "light_mode": False}, ok=False, user_touched=False,
                      mode="erase", L=None, shrink="", alloc=0, free=-1, plan={"del": [], "use": {}, "create": []}, newform=None,
                      net={"base": "", "custom": "", "online": None, "info": None, "skip": {}, "init": False, "err": "", "nets": None, "msg": ""})
        self.INFO = self.get("/api/info"); self.DISKS = self.get("/api/disks"); self.cur = 0; self.seq = 0; self.pages = {}; self.nextid = 1
        self.S["timezone"] = "UTC"
        self.win = None

    # ---------------------------------------------------------------- api
    def get(self, path):
        with urllib.request.urlopen(self.srv.url.rstrip("/") + path, timeout=120) as r: return json.loads(r.read().decode())

    def post(self, path, body):
        rq = urllib.request.Request(self.srv.url.rstrip("/") + path, data=json.dumps(body).encode(), method="POST", headers={"X-Token": self.srv.token})
        with urllib.request.urlopen(rq, timeout=300) as r: return json.loads(r.read().decode())

    def bg(self, fn, cb=None):
        def run():
            try: r = fn()
            except Exception as e: r = {"error": repr(e)}
            if cb: GLib.idle_add(lambda: (cb(r), False)[1])
        threading.Thread(target=run, daemon=True).start()

    def t(self, k):
        v = (T.get(self.S["lang"]) or {}).get(k)
        return v if v is not None else T["en"].get(k, k)

    @property
    def rtl(self): return self.S["lang"] in RTL

    # ---------------------------------------------------------------- small widgets
    def lab(self, text, css=None, wrap=True, xalign=0.0, selectable=False):
        l = Gtk.Label(label=text); l.set_xalign(xalign); l.set_line_wrap(wrap)
        if css:
            for c in css.split(): l.get_style_context().add_class(c)
        return l

    def box(self, vertical=True, spacing=8, css=None):
        b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL, spacing=spacing)
        if css:
            for c in css.split(): b.get_style_context().add_class(c)
        return b

    def clear(self, c):
        for ch in c.get_children(): c.remove(ch)

    def button(self, text, cb, css="btn"):
        b = Gtk.Button(label=text)
        for c in css.split(): b.get_style_context().add_class(c)
        b.connect("clicked", lambda *a: cb()); return b

    def row(self, title, sub=None, right=None):
        r = self.box(False, 14, "row"); tb = self.box(True, 2)
        tb.pack_start(self.lab(title, "rowt"), False, False, 0)
        if sub: tb.pack_start(self.lab(sub, "dim"), False, False, 0)
        r.pack_start(tb, True, True, 0)
        if right is not None: r.pack_end(right, False, False, 0)
        return r

    def switch(self, on, cb):
        s = Gtk.Switch(); s.set_active(on); s.set_valign(Gtk.Align.CENTER); s.connect("notify::active", lambda w, p: cb(w.get_active())); return s

    def page(self, title, sub, scroll=True):
        outer = self.box(True, 6); outer.set_margin_start(18); outer.set_margin_end(18)
        outer.pack_start(self.lab(title, "h1"), False, False, 0)
        if sub: outer.pack_start(self.lab(sub, "sub"), False, False, 6)
        body = self.box(True, 10)
        if scroll:
            sw = Gtk.ScrolledWindow(); sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC); sw.add(body); sw.set_vexpand(True); outer.pack_start(sw, True, True, 6)
        else: outer.pack_start(body, True, True, 6)
        return outer, body

    # ---------------------------------------------------------------- window
    def run(self):
        prov = Gtk.CssProvider(); prov.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        scr = Gdk.Screen.get_default()
        self.win = Gtk.Window(title="LMG OS Setup"); self.win.set_default_size(min(scr.get_width(), 1280), min(scr.get_height(), 800))
        self.win.connect("delete-event", lambda *a: not DEV)
        self.wall = None
        try:
            pb = GdkPixbuf.Pixbuf.new_from_file(setup_server.WALL); w, h = pb.get_width(), pb.get_height()
            small = pb.scale_simple(max(8, w // 28), max(8, h // 28), GdkPixbuf.InterpType.BILINEAR)
            self.wall = small.scale_simple(w // 2, h // 2, GdkPixbuf.InterpType.BILINEAR)
        except Exception as e: print("wallpaper:", e, file=sys.stderr)
        self.build()
        self.win.show_all()
        if not DEV and not os.environ.get("LMG_SETUP_NOFULL"):
            self.win.set_decorated(False); self.win.resize(scr.get_width(), scr.get_height()); self.win.move(0, 0); self.win.fullscreen()
        self.srv.ready = True
        if DEV: GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGTERM, lambda: (Gtk.main_quit(), False)[1])
        Gtk.main()

    def draw_bg(self, w, cr):
        a = w.get_allocation(); W, H = a.width, a.height
        if self.wall:
            s = max(W / self.wall.get_width(), H / self.wall.get_height()); cr.save(); cr.scale(s, s)
            Gdk.cairo_set_source_pixbuf(cr, self.wall, 0, 0); cr.paint(); cr.restore()
        g = cairo.RadialGradient(W / 2, H * .4, 10, W / 2, H * .4, max(W, H) * .75)
        g.add_color_stop_rgba(0, .01, .02, .05, .12); g.add_color_stop_rgba(1, .01, .02, .05, .80); cr.set_source(g); cr.paint()
        return False

    def build(self):
        S = self.S
        Gtk.Widget.set_default_direction(Gtk.TextDirection.RTL if self.rtl else Gtk.TextDirection.LTR)
        if self.win.get_child(): self.win.remove(self.win.get_child())
        ov = Gtk.Overlay(); bg = Gtk.DrawingArea(); bg.connect("draw", self.draw_bg); ov.add(bg)
        root = self.box(False, 24, "root"); root.set_margin_top(28); root.set_margin_bottom(28); root.set_margin_start(34); root.set_margin_end(34)
        side = self.box(True, 6, "side"); side.set_size_request(250, -1)
        br = self.box(False, 10)
        try:
            pb = GdkPixbuf.Pixbuf.new_from_file_at_size(setup_server.LOGO, 44, 44); br.pack_start(Gtk.Image.new_from_pixbuf(pb), False, False, 0)
        except Exception: pass
        bt = self.box(True, 0); bt.pack_start(self.lab("LMG OS", "rowt"), False, False, 0); bt.pack_start(self.lab("" if self.INFO.get("variant") == "net" else (("v" + self.INFO["version"]) if self.INFO.get("version") else ""), "dim"), False, False, 0)
        br.pack_start(bt, False, False, 0); side.pack_start(br, False, False, 14)
        self.stepw = {}
        for i, pid in enumerate(ORDER):
            if not self.vis(pid): continue
            r = self.box(False, 10, "step"); dot = self.lab(str(i + 1), "dot", False, 0.5); dot.set_size_request(24, 24)
            r.pack_start(dot, False, False, 0); r.pack_start(self.lab(self.t("s_" + pid), "step"), False, False, 0)
            side.pack_start(r, False, False, 3); self.stepw[pid] = (r, dot)
        side.pack_start(Gtk.Box(), True, True, 0)
        side.pack_start(self.lab("%s\n%s" % (self.INFO.get("ram", ""), "UEFI" if self.INFO.get("uefi") else "BIOS"), "dim"), False, False, 0)
        if self.INFO.get("kiosk"): side.pack_start(self.button("⏻ " + self.t("poweroff"), lambda: self.post("/api/poweroff", {}), "btn ghost small"), False, False, 8)
        main = self.box(True, 8)
        self.stack = Gtk.Stack(); self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE); self.stack.set_transition_duration(300); self.stack.set_vexpand(True)
        self.pages = {}
        for pid in ORDER:
            w = getattr(self, "pg_" + pid)(); self.pages[pid] = w; self.stack.add_named(w, pid)
        main.pack_start(self.stack, True, True, 0)
        self.nav = self.box(False, 16)
        self.back_b = self.button(self.t("back"), lambda: self.go(-1), "btn ghost"); self.next_b = self.button(self.t("next"), lambda: self.go(1), "btn")
        self.nav.pack_start(self.back_b, False, False, 0); self.nav.pack_end(self.next_b, False, False, 0); main.pack_start(self.nav, False, False, 0)
        root.pack_start(side, False, False, 0); root.pack_start(main, True, True, 0)
        ov.add_overlay(root); self.win.add(ov); self.win.show_all()
        self.show(self.cur, True)

    def vis(self, pid): return self.INFO.get("variant") == "net" if pid == "net" else True

    def idx_next(self, i, d):
        k = i + d
        while 0 <= k < len(ORDER) and not self.vis(ORDER[k]): k += d
        return k

    def show(self, i, first=False):
        self.cur = i; pid = ORDER[i]
        self.stack.set_visible_child_name(pid)
        for k, (r, dot) in self.stepw.items():
            ki = ORDER.index(k); sc = r.get_style_context()
            for c in ("on", "past"): sc.remove_class(c)
            if ki == i: sc.add_class("on")
            elif ki < i: sc.add_class("past")
            dot.set_text("✓" if ki < i else str(ki + 1))
        if pid == "sum": self.summary()
        if pid == "net" and not first: self.net_check()
        self.update_nav()

    def go(self, d):
        pid = ORDER[self.cur]
        if d > 0:
            if pid == "user" and not self.user_ok(): self.user_errors(); return
            if not self.valid(pid): return
            if pid == "sum": return self.start_install()
            if pid == "check" and not self.DISKS: self.DISKS = self.get("/api/disks")
            self.show(self.idx_next(self.cur, 1))
        elif self.cur > 0: self.show(self.idx_next(self.cur, -1))

    def update_nav(self):
        pid = ORDER[self.cur]; self.next_b.set_sensitive(self.valid(pid))
        self.next_b.set_label(self.t("install") if pid == "sum" else self.t("next"))
        sc = self.next_b.get_style_context(); (sc.add_class if pid == "sum" else sc.remove_class)("danger")
        self.nav.set_visible(pid != "ins"); self.back_b.set_visible(self.cur > 0)

    def valid(self, pid):
        S = self.S
        if pid == "net": return bool(S["net"]["online"] and S["net"]["info"])
        if pid == "disk": return self.disk_ok()
        if pid == "user": return self.user_ok()
        if pid == "sum": return S["ok"]
        return True

    # ---------------------------------------------------------------- pages
    def pg_lang(self):
        outer, body = self.page(self.t("h_lang"), self.t("d_lang"))
        fb = Gtk.FlowBox(); fb.set_selection_mode(Gtk.SelectionMode.NONE); fb.set_max_children_per_line(4); fb.set_min_children_per_line(2); fb.set_row_spacing(10); fb.set_column_spacing(10); fb.set_homogeneous(True)
        NOFONT = {"hi": "Hindi"}      # no Devanagari font in this small image (Chinese, Japanese and Korean come from fonts-droid-fallback)
        for l in LANGS:
            b = Gtk.Button(label=NOFONT.get(l[0], l[1])); sc = b.get_style_context(); sc.add_class("opt")
            if l[0] == self.S["langId"]: sc.add_class("sel")
            b.connect("clicked", lambda w, l=l: self.pick_lang(l)); fb.add(b)
        body.pack_start(fb, False, False, 0); return outer

    def pick_lang(self, l):
        S = self.S; S["langId"] = l[0]; S["lang"] = l[2] if l[2] in T else "en"; S["locale"] = l[3]; lay = l[4]
        S["layout"] = lay
        self.build(); self.show(self.cur, True)

    def pg_check(self):
        outer, body = self.page(self.t("h_check"), self.t("d_check"))
        I = self.INFO
        for k, v in ((self.t("ram"), I.get("ram") or self.t("none")), (self.t("cpu"), I.get("cpu") or self.t("none")), (self.t("boot"), self.t("uefi") if I.get("uefi") else self.t("bios"))):
            body.pack_start(self.row(k, None, self.lab(v, "rowt", False)), False, False, 0)
        try:
            if float((I.get("ram") or "0").split()[0]) < 2: w = self.box(True, 0, "warn"); w.pack_start(self.lab(self.t("lowram")), False, False, 0); body.pack_start(w, False, False, 0)
        except Exception: pass
        return outer

    # ---- download page
    def pg_net(self):
        outer, body = self.page(self.t("h_net"), self.t("d_net")); self.net_body = body; self.render_net(); return outer

    def net_total(self):
        i = self.S["net"]["info"]
        if not i: return 0
        return i["base_size"] + sum(v["size"] for k, v in i["layers"].items() if not self.S["net"]["skip"].get(k))

    def net_raw(self):
        i = self.S["net"]["info"]
        if not i: return 0
        return i["base_raw"] + sum(v["raw"] for k, v in i["layers"].items() if not self.S["net"]["skip"].get(k))

    def net_check(self):
        n = self.S["net"]; n["online"] = None; n["err"] = ""; self.render_net()
        q = "?base=" + urllib.parse.quote(n["custom"]) if n["custom"] else ""
        def done(r):
            n["online"] = bool(r.get("online")); n["base"] = r.get("base", ""); n["info"] = r.get("info"); n["err"] = r.get("error", "")
            if r.get("info") and not n["init"]:
                n["init"] = True
                for k, v in r["info"]["layers"].items(): n["skip"][k] = not v.get("default", True)
            self.render_net(); self.update_nav()
        self.bg(lambda: self.get("/api/net" + q), done)

    def render_net(self):
        b = self.net_body; n = self.S["net"]; self.clear(b); fa = self.rtl
        if n["online"] is None: b.pack_start(self.row(self.t("net_wait")), False, False, 0)
        elif not n["online"] or not n["info"]:
            w = self.box(True, 0, "warn"); w.pack_start(self.lab((self.t("net_err") + n["err"]) if n["online"] else self.t("net_off")), False, False, 0); b.pack_start(w, False, False, 0)
            r = self.box(False, 10); r.pack_start(self.button(self.t("net_try"), self.net_check), False, False, 0)
            r.pack_start(self.button(self.t("net_scan"), self.net_scan, "btn ghost"), False, False, 0); b.pack_start(r, False, False, 0)
            if n["nets"] is not None:
                b.pack_start(self.lab(self.t("net_wifi"), "dim"), False, False, 0)
                for w_ in n["nets"]:
                    btn = Gtk.Button(); btn.get_style_context().add_class("disk")
                    bx = self.box(False, 12); bx.pack_start(self.lab(w_["ssid"], "rowt"), True, True, 0); bx.pack_end(self.lab(("🔒 " if w_["secure"] else "") + "%d%%" % w_["signal"], "dim", False), False, False, 0); btn.add(bx)
                    btn.connect("clicked", lambda x, w_=w_: self.wifi_pick(w_)); b.pack_start(btn, False, False, 0)
            if n["msg"]: m = self.box(True, 0, "warn"); m.pack_start(self.lab(n["msg"]), False, False, 0); b.pack_start(m, False, False, 0)
        else:
            i = n["info"]
            b.pack_start(self.row("✔ " + re.sub(r"\s{2,}", " ", re.sub(r"\s+([.,;:!\u060c\u3002\uff0e])", r"\1", self.t("net_ok").replace("%s", ""))).strip()), False, False, 0)
            b.pack_start(self.row(self.t("net_base"), None, self.lab(fmt(i["base_size"]), "rowt", False)), False, False, 0)
            for k, v in i["layers"].items():
                sw = self.switch(not n["skip"].get(k), lambda on, k=k: (n["skip"].__setitem__(k, not on), self.render_net()))
                b.pack_start(self.row(v["label_fa"] if fa else v["label"], ((v["desc_fa"] if fa else v["desc"]) + " · " + fmt(v["size"])), sw), False, False, 0)
            b.pack_start(self.row(self.t("net_total"), self.t("net_after").replace("%s", fmt(self.net_raw() + 2 * GiB)), self.lab(fmt(self.net_total()), "big2", False)), False, False, 0)
        ex = Gtk.Expander(label=self.t("net_src")); eb = self.box(False, 8); self.src_e = Gtk.Entry(); self.src_e.set_text(n["custom"]); self.src_e.set_placeholder_text("https://"); self.src_e.set_hexpand(True)
        eb.pack_start(self.src_e, True, True, 0); eb.pack_start(self.button(self.t("net_use"), self.net_use, "btn ghost"), False, False, 0); ex.add(eb); b.pack_start(ex, False, False, 4)
        b.show_all()

    def net_use(self):
        n = self.S["net"]; n["custom"] = self.src_e.get_text().strip().rstrip("/"); n["init"] = False; self.net_check()

    def net_scan(self):
        n = self.S["net"]; n["msg"] = ""
        def done(r): n["nets"] = r.get("nets", []); self.render_net()
        self.bg(lambda: self.get("/api/wifi"), done)

    def wifi_pick(self, w):
        n = self.S["net"]
        def join(pw):
            def done(r):
                if r.get("ok"): n["nets"] = None; self.net_check()
                else: n["msg"] = self.t("net_failed") + r.get("error", ""); self.render_net()
            self.bg(lambda: self.post("/api/wifi", {"ssid": w["ssid"], "pass": pw}), done)
        if not w["secure"]: return join("")
        d = Gtk.Dialog(title=w["ssid"], transient_for=self.win, modal=True); e = Gtk.Entry(); e.set_visibility(False); e.set_placeholder_text(self.t("net_pass")); e.set_activates_default(True)
        d.get_content_area().add(e); d.add_button(self.t("cancel") if "cancel" in T["en"] else "Cancel", Gtk.ResponseType.CANCEL); d.add_button(self.t("net_join"), Gtk.ResponseType.OK)
        d.set_default_response(Gtk.ResponseType.OK); d.show_all()
        if d.run() == Gtk.ResponseType.OK: pw = e.get_text(); d.destroy(); join(pw)
        else: d.destroy()

    # ---- install type page
    def pg_disk(self):
        outer, body = self.page(self.t("h_disk"), self.t("d_disk"), scroll=False)
        self.modes_box = Gtk.FlowBox(); self.modes_box.set_selection_mode(Gtk.SelectionMode.NONE); self.modes_box.set_max_children_per_line(4); self.modes_box.set_min_children_per_line(2); self.modes_box.set_homogeneous(True); self.modes_box.set_column_spacing(8)
        body.pack_start(self.modes_box, False, False, 0)
        sw = Gtk.ScrolledWindow(); sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC); self.disk_body = self.box(True, 10); sw.add(self.disk_body); body.pack_start(sw, True, True, 0)
        self.render_modes(); self.render_body(); return outer

    def render_modes(self):
        self.clear(self.modes_box)
        for m, ic in (("erase", "🧹"), ("alongside", "🪟"), ("free", "📦"), ("manual", "🛠️")):
            b = Gtk.Button(); sc = b.get_style_context(); sc.add_class("mode")
            if self.S["mode"] == m: sc.add_class("sel")
            bx = self.box(True, 3); bx.pack_start(self.lab(ic + " " + self.t("m_" + m), "rowt"), False, False, 0); d_ = self.lab(self.t("m_" + m + "_d"), "dim"); d_.set_max_width_chars(24); bx.pack_start(d_, False, False, 0); b.add(bx)
            b.connect("clicked", lambda w, m=m: self.pick_mode(m)); self.modes_box.add(b)
        self.modes_box.show_all()

    def pick_mode(self, m):
        S = self.S; S["mode"] = m; S["ok"] = False; S["newform"] = None
        if not S["disk"] and len(self.DISKS) == 1: self.pick_disk(self.DISKS[0]["dev"]); return
        if S["disk"] and m != "erase" and not S["L"]: self.pick_disk(S["disk"]); return
        self.render_modes(); self.render_body(); self.update_nav()

    def pick_disk(self, dev):
        S = self.S; S["disk"] = dev; S["L"] = None; S["shrink"] = ""; S["free"] = -1; S["plan"] = {"del": [], "use": {}, "create": []}; S["newform"] = None
        self.render_modes(); self.render_body(); self.update_nav()
        if S["mode"] != "erase":
            self.seq += 1; my = self.seq
            def done(L):
                if my != self.seq: return
                S["L"] = None if L.get("error") else L
                if S["mode"] == "alongside":
                    c = self.shrinkables()
                    if c: self.pick_shrink(c[0]["dev"], True)
                self.render_body(); self.update_nav()
            self.bg(lambda: self.get("/api/layout?disk=" + urllib.parse.quote(dev)), done)

    def parts(self): return [p for p in self.S["L"]["parts"] if p["kind"] == "part"] if self.S["L"] else []
    def shrinkables(self): return [p for p in self.parts() if p.get("can_shrink") and p.get("min") and p["size"] - p["min"] >= 10 * GiB]
    def frees(self): return [p for p in self.S["L"]["parts"] if p["kind"] == "free" and p["size"] >= 10 * GiB] if self.S["L"] else []

    def disk_cards(self, parent):
        fb = Gtk.FlowBox(); fb.set_selection_mode(Gtk.SelectionMode.NONE); fb.set_max_children_per_line(3); fb.set_homogeneous(True); fb.set_column_spacing(8); fb.set_row_spacing(8)
        for d in self.DISKS:
            b = Gtk.Button(); sc = b.get_style_context(); sc.add_class("disk")
            if self.S["disk"] == d["dev"]: sc.add_class("sel")
            bx = self.box(False, 12); bx.pack_start(self.lab("🔌" if d.get("removable") else "⚡" if d.get("ssd") else "💽", None, False), False, False, 0)
            tb = self.box(True, 2); tb.pack_start(self.lab("%s · %s" % (d["model"], fmt(d["size"])), "rowt"), False, False, 0)
            tb.pack_start(self.lab(d["dev"] + ((" · " + d["tran"]) if d.get("tran") else ""), "dim"), False, False, 0)
            if d.get("found"): tb.pack_start(self.lab(" · ".join(d["found"]), "tag", False), False, False, 0)
            bx.pack_start(tb, True, True, 0); b.add(bx); b.connect("clicked", lambda w, d=d: self.pick_disk(d["dev"])); fb.add(b)
        parent.pack_start(self.lab(self.t("pick_disk"), "dim"), False, False, 0); parent.pack_start(fb, False, False, 0)

    def map_widget(self, items):
        da = Gtk.DrawingArea(); da.set_size_request(-1, 46)
        total = sum(i["size"] for i in items) or 1
        def draw(w, cr):
            W = w.get_allocated_width(); H = w.get_allocated_height(); x = 0.0
            for it in items:
                ww = max(W * it["size"] / total, 6)
                col = {"free": (.25, .28, .34), "lmg": (.0, .62, 1.0), "win": (.5, .69, 1.0), "lin": (1.0, .69, .4), "esp": (.2, .88, .63), "oth": (.6, .66, .77)}[it["cls"]]
                cr.set_source_rgb(*col); r = 8; cr.new_sub_path(); cr.arc(x + ww - 2 - r, r, r, -math.pi / 2, 0); cr.arc(x + ww - 2 - r, H - r, r, 0, math.pi / 2); cr.arc(x + r, H - r, r, math.pi / 2, math.pi); cr.arc(x + r, r, r, math.pi, 1.5 * math.pi); cr.close_path(); cr.fill()
                if ww > 60:
                    cr.set_source_rgb(.02, .06, .12); cr.set_font_size(11); txt = it["text"]; cr.move_to(x + 8, H / 2 + 4); cr.show_text(txt[:int(ww / 7)])
                x += ww
            return False
        da.connect("draw", draw); return da

    def cls(self, p):
        if p.get("new"): return "lmg"
        if p.get("esp"): return "esp"
        if "Windows" in (p.get("os") or "") or p.get("fs") == "ntfs": return "win"
        if p.get("os") or p.get("fs") in ("ext4", "btrfs", "xfs"): return "lin"
        return "oth"

    def map_items(self, parts):
        out = []
        for p in parts:
            if p["kind"] == "free": out.append({"size": p["size"], "cls": "free", "text": self.t("map_free") + " " + fmt(p["size"])})
            else: out.append({"size": p["size"], "cls": self.cls(p), "text": ("LMG OS" if p.get("new") else (p.get("os") or p.get("label") or p.get("fs") or "")) + " " + fmt(p["size"])})
        return out

    def enc_rows(self, b):
        S = self.S
        b.pack_start(self.row(self.t("enc"), self.t("enc_d"), self.switch(S["encrypt"], lambda on: (S.__setitem__("encrypt", on), self.render_body(), self.update_nav()))), False, False, 0)
        if S["encrypt"]:
            e = Gtk.Entry(); e.set_visibility(False); e.set_placeholder_text(self.t("pass_luks")); e.set_text(S["luks_pass"]); e.connect("changed", lambda w: (S.__setitem__("luks_pass", w.get_text()), self.update_nav()))
            b.pack_start(e, False, False, 0)

    def render_body(self):
        b = self.disk_body; S = self.S; self.clear(b)
        if not self.DISKS: w = self.box(True, 0, "warn"); w.pack_start(self.lab(self.t("nodisk")), False, False, 0); b.pack_start(w, False, False, 0); b.show_all(); return
        self.disk_cards(b); m = S["mode"]
        if m == "erase" and S["disk"]:
            b.pack_start(self.map_widget(self.map_items([{"kind": "part", "new": True, "size": 1, "label": "LMG OS"}])), False, False, 0); self.enc_rows(b)
        elif S["disk"] and not S["L"]: b.pack_start(self.lab("…", "sub"), False, False, 0)
        elif S["L"] and S["disk"]:
            if m == "alongside": self.along_ui(b)
            elif m == "free": self.free_ui(b)
            elif m == "manual": self.manual_ui(b)
        b.show_all()

    # alongside
    def pick_shrink(self, dev, quiet=False):
        S = self.S; S["shrink"] = dev; p = next(x for x in self.parts() if x["dev"] == dev); mx = (p["size"] - p["min"]) // GiB
        S["alloc"] = max(10, min(mx, p["size"] // 2 // GiB))
        if not quiet: self.render_body(); self.update_nav()

    def along_ui(self, b):
        S = self.S; c = self.shrinkables(); b.pack_start(self.lab(self.t("pick_part"), "dim"), False, False, 0)
        if not c: w = self.box(True, 0, "warn"); w.pack_start(self.lab(self.t("noshrink")), False, False, 0); b.pack_start(w, False, False, 0); return
        for p in c:
            bt = Gtk.Button(); sc = bt.get_style_context(); sc.add_class("disk")
            if S["shrink"] == p["dev"]: sc.add_class("sel")
            bx = self.box(True, 2); bx.pack_start(self.lab(p.get("os") or p.get("label") or p["fs"], "rowt"), False, False, 0)
            bx.pack_start(self.lab("%s · %s · %s %s" % (p["dev"], fmt(p["size"]), self.t("usedby"), fmt(p.get("used") or 0)), "dim"), False, False, 0); bt.add(bx)
            bt.connect("clicked", lambda w, p=p: self.pick_shrink(p["dev"])); b.pack_start(bt, False, False, 0)
        p = next((x for x in self.parts() if x["dev"] == S["shrink"]), None)
        if not p: return
        mx = (p["size"] - p["min"]) // GiB; a = min(S["alloc"], mx)
        top = self.box(False, 8); top.pack_start(self.lab(self.t("give")), True, True, 0); av = self.lab("%d GB" % a, "big2", False); top.pack_end(av, False, False, 0); b.pack_start(top, False, False, 0)
        sc = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 10, max(11, mx), 1); sc.set_draw_value(False); sc.set_value(a); b.pack_start(sc, False, False, 0)
        info = self.lab("", "dim"); b.pack_start(info, False, False, 0)
        mp = self.box(True, 0); b.pack_start(mp, False, False, 0)
        w = self.box(True, 0, "warn"); w.pack_start(self.lab("⚠ " + self.t("shrinkwarn")), False, False, 0); b.pack_start(w, False, False, 0)
        def upd(*_):
            S["alloc"] = int(sc.get_value()); av.set_text("%d GB" % S["alloc"]); give = S["alloc"] * GiB
            info.set_text(self.t("keep").replace("%s", p.get("os") or p["dev"]) + ": " + fmt(p["size"] - give) + " · " + self.t("minleft").replace("%s", fmt(p["min"])))
            items = []
            for x in S["L"]["parts"]:
                if x is p: items += [dict(x, size=x["size"] - give), {"kind": "part", "new": True, "size": give, "label": "LMG OS"}]
                else: items.append(x)
            self.clear(mp); mp.pack_start(self.map_widget(self.map_items(items)), False, False, 0); mp.show_all()
        sc.connect("value-changed", upd); upd(); self.enc_rows(b)

    # free space
    def free_ui(self, b):
        S = self.S; f = self.frees(); b.pack_start(self.lab(self.t("pick_free"), "dim"), False, False, 0)
        if not f: w = self.box(True, 0, "warn"); w.pack_start(self.lab(self.t("nofree")), False, False, 0); b.pack_start(w, False, False, 0); return
        b.pack_start(self.map_widget(self.map_items([dict(p, new=True) if (S["free"] >= 0 and p is f[S["free"]]) else p for p in S["L"]["parts"]])), False, False, 0)
        for i, p in enumerate(f):
            bt = Gtk.Button(); sc = bt.get_style_context(); sc.add_class("disk")
            if S["free"] == i: sc.add_class("sel")
            bt.add(self.lab("📦 %s  %s" % (fmt(p["size"]), self.t("map_free")), "rowt")); bt.connect("clicked", lambda w, i=i: (S.__setitem__("free", i), S.__setitem__("alloc", f[i]["size"] // GiB), self.render_body(), self.update_nav()))
            b.pack_start(bt, False, False, 0)
        if S["free"] >= 0:
            p = f[S["free"]]; mx = p["size"] // GiB; a = min(S["alloc"] or mx, mx)
            top = self.box(False, 8); top.pack_start(self.lab(self.t("give")), True, True, 0); av = self.lab("%d GB" % a, "big2", False); top.pack_end(av, False, False, 0); b.pack_start(top, False, False, 0)
            sc = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 10, max(11, mx), 1); sc.set_draw_value(False); sc.set_value(a); S["alloc"] = a
            sc.connect("value-changed", lambda w: (S.__setitem__("alloc", int(w.get_value())), av.set_text("%d GB" % int(w.get_value())))); b.pack_start(sc, False, False, 0); self.enc_rows(b)

    # manual
    def mname(self, m): return {"": self.t("u_none"), "/": self.t("u_root"), "/home": self.t("u_home"), "/boot": self.t("u_boot"), "/boot/efi": self.t("u_efi"), "swap": self.t("u_swap")}[m]

    def segs(self):
        S = self.S; occ = [dict(p, ex=True) for p in S["L"]["parts"] if p["kind"] == "part" and p["dev"] not in S["plan"]["del"]]
        for c in S["plan"]["create"]:
            occ.append({"kind": "part", "new": True, "dev": "", "start": c["start"], "end": c["end"], "size": c["end"] - c["start"] + 1, "fs": c["fs"], "mount": c["mount"], "flag": c["flag"], "id": c["id"],
                        "label": "BIOS" if c["flag"] == "bios_grub" else ("EFI" if c["flag"] == "esp" else ""), "os": ""})
        occ.sort(key=lambda x: x["start"]); out = []; last = max(p["end"] for p in S["L"]["parts"]); cur = MiB
        def fr(s, e):
            s = -(-s // MiB) * MiB; e = ((e + 1) // MiB) * MiB - 1
            if e - s + 1 >= 8 * MiB: out.append({"kind": "free", "start": s, "end": e, "size": e - s + 1})
        for o in occ:
            if o["start"] > cur: fr(cur, o["start"] - 1)
            out.append(o); cur = o["end"] + 1
        fr(cur, last); return out

    def use_of(self, p):
        if p.get("new"): return {"mount": p.get("mount") or "", "format": True, "fs": p["fs"]}
        return self.S["plan"]["use"].get(p["dev"], {"mount": "", "format": False, "fs": p["fs"]})

    def plan_items(self):
        out = []
        for s in self.segs():
            if s["kind"] != "part": continue
            u = self.use_of(s); out.append(dict(s, mount=u["mount"], format=u["format"], fs2=u.get("fs") or s["fs"]))
        return out

    def plan_errors(self):
        S = self.S; e = []; it = [i for i in self.plan_items() if i["mount"]]; r = [i for i in it if i["mount"] == "/"]
        if len(r) != 1: e.append(self.t("e_root"))
        else:
            if r[0]["size"] < 8 * GiB: e.append(self.t("e_rootsz"))
            if r[0]["fs2"] not in ("ext4", "btrfs", "xfs") or not r[0]["format"]: e.append(self.t("e_rootfs"))
        ms = [i["mount"] for i in it if i["mount"] != "swap"]
        if len(set(ms)) != len(ms): e.append(self.t("e_dup"))
        if self.INFO.get("uefi"):
            x = [i for i in it if i["mount"] == "/boot/efi"]
            if len(x) != 1 or x[0]["fs2"] not in ("fat32", "vfat") or x[0]["size"] < 90 * MiB: e.append(self.t("e_efi"))
        elif S["L"]["table"] == "gpt" and not any(s["kind"] == "part" and (s.get("bios_grub") or s.get("flag") == "bios_grub") for s in self.segs()): e.append(self.t("e_bios"))
        if S["encrypt"]:
            bb = [i for i in it if i["mount"] == "/boot"]
            if len(bb) != 1 or bb[0]["fs2"] != "ext4": e.append(self.t("e_boot"))
        return e

    def combo(self, options, active, cb):
        c = Gtk.ComboBoxText()
        for v, label in options: c.append(v, label)
        c.set_active_id(active); c.connect("changed", lambda w: cb(w.get_active_id())); return c

    def manual_ui(self, b):
        S = self.S; sg = self.segs(); fsl = self.INFO.get("fs") or ["ext4", "fat32", "swap"]
        b.pack_start(self.map_widget(self.map_items(sg)), False, False, 0)
        g = Gtk.Grid(); g.set_column_spacing(14); g.set_row_spacing(6)
        for c, h in enumerate((self.t("p_dev"), self.t("p_type"), self.t("p_size"), self.t("p_mount"), self.t("p_fmt"), "")): g.attach(self.lab(h, "dim", False), c, 0, 1, 1)
        r = 1
        for i, p in enumerate(sg):
            if p["kind"] == "free":
                g.attach(self.lab("—", "dim", False), 0, r, 1, 1); g.attach(self.lab(self.t("map_free"), "dim", False), 1, r, 1, 1); g.attach(self.lab(fmt(p["size"]), None, False), 2, r, 1, 1)
                g.attach(self.button("＋ " + self.t("newp"), lambda p=p: self.new_form(p), "small"), 5, r, 1, 1); r += 1; continue
            u = self.use_of(p); isb = p.get("bios_grub") or p.get("flag") == "bios_grub"
            g.attach(self.lab("(new)" if p.get("new") else p["dev"], None, False), 0, r, 1, 1)
            g.attach(self.lab("%s %s" % (p.get("os") or p.get("label") or "", "BIOS boot" if isb else p["fs"]), None, False), 1, r, 1, 1); g.attach(self.lab(fmt(p["size"]), None, False), 2, r, 1, 1)
            if isb: g.attach(self.lab("—", None, False), 3, r, 1, 1)
            else: g.attach(self.combo([(m, self.mname(m)) for m in MOUNTS], u["mount"], lambda v, p=p: self.set_mount(p, v)), 3, r, 1, 1)
            if not p.get("new") and u["mount"] and not isb:
                fb = self.box(False, 6); cb = Gtk.CheckButton(); cb.set_active(u["format"]); cb.connect("toggled", lambda w, p=p: self.set_format(p, w.get_active())); fb.pack_start(cb, False, False, 0)
                if u["format"]: fb.pack_start(self.combo([(f, f) for f in fsl if f != "swap" or u["mount"] == "swap"], u.get("fs") or p["fs"], lambda v, p=p: (S["plan"]["use"][p["dev"]].__setitem__("fs", v), self.update_nav())), False, False, 0)
                g.attach(fb, 4, r, 1, 1)
            elif p.get("new"): g.attach(self.lab(u["fs"], "dim", False), 4, r, 1, 1)
            if p.get("new"): g.attach(self.button("✕", lambda p=p: self.undo_new(p["id"]), "small"), 5, r, 1, 1)
            else: g.attach(self.button("🗑 " + self.t("del"), lambda p=p: self.del_part(p["dev"]), "small"), 5, r, 1, 1)
            r += 1
        for d in S["plan"]["del"]:
            g.attach(self.lab(d, "dim", False), 0, r, 1, 1); g.attach(self.lab("✕", "bad", False), 1, r, 1, 1); g.attach(self.button("↺", lambda d=d: self.restore(d), "small"), 5, r, 1, 1); r += 1
        b.pack_start(g, False, False, 0)
        nf = S["newform"]
        if nf: self.newform_ui(b, nf, fsl)
        er = self.plan_errors()
        if er: w = self.box(True, 2, "warn"); w.pack_start(self.lab(self.t("errs"), "rowt"), False, False, 0); [w.pack_start(self.lab("• " + x), False, False, 0) for x in er]; b.pack_start(w, False, False, 0)
        b.pack_start(self.button("↺ " + self.t("undo"), self.undo_all, "btn ghost small"), False, False, 0); self.enc_rows(b)

    def refresh_manual(self): self.render_body(); self.update_nav()
    def new_form(self, f): self.S["newform"] = {"start": f["start"], "end": f["end"], "size": f["size"], "fs": "ext4", "mb": f["size"] // MiB, "mount": ""}; self.refresh_manual()
    def del_part(self, dev): self.S["plan"]["del"].append(dev); self.S["plan"]["use"].pop(dev, None); self.refresh_manual()
    def restore(self, d): self.S["plan"]["del"] = [x for x in self.S["plan"]["del"] if x != d]; self.refresh_manual()
    def undo_new(self, i): self.S["plan"]["create"] = [c for c in self.S["plan"]["create"] if c["id"] != i]; self.refresh_manual()
    def undo_all(self): self.S["plan"] = {"del": [], "use": {}, "create": []}; self.S["newform"] = None; self.refresh_manual()

    def set_mount(self, p, v):
        S = self.S
        if p.get("new"):
            for c in S["plan"]["create"]:
                if c["id"] == p["id"]: c["mount"] = v
        else:
            u = S["plan"]["use"].setdefault(p["dev"], {"mount": "", "format": False, "fs": p["fs"]}); u["mount"] = v
            if v in ("/", "swap"):
                u["format"] = True
                if v == "swap": u["fs"] = "swap"
                elif u["fs"] not in ("ext4", "btrfs", "xfs"): u["fs"] = "ext4"
            if v == "/boot/efi" and p["fs"] != "fat32": u["format"] = True; u["fs"] = "fat32"
        self.refresh_manual()

    def set_format(self, p, on): self.S["plan"]["use"][p["dev"]]["format"] = on; self.refresh_manual()

    def newform_ui(self, b, nf, fsl):
        S = self.S; f = self.box(True, 8, "card"); f.set_margin_top(4)
        f.pack_start(self.lab(self.t("newp") + " · " + fmt(nf["size"]), "rowt"), False, False, 0)
        r = self.box(False, 12); fs = self.combo([(x, x) for x in fsl] + [("biosgrub", self.t("f_biosgrub"))], nf["fs"], lambda v: nf.__setitem__("fs", v))
        sz = Gtk.SpinButton.new_with_range(1, max(1, nf["size"] // MiB), 1); sz.set_value(nf["mb"]); mt = self.combo([(m, self.mname(m)) for m in MOUNTS], nf["mount"], lambda v: nf.__setitem__("mount", v))
        for lbl, w in ((self.t("fs"), fs), (self.t("sz"), sz), (self.t("p_mount"), mt)):
            c = self.box(True, 2); c.pack_start(self.lab(lbl, "dim"), False, False, 0); c.pack_start(w, False, False, 0); r.pack_start(c, False, False, 0)
        f.pack_start(r, False, False, 0)
        def ok():
            mb = max(1, min(nf["size"] // MiB, int(sz.get_value()))); start = -(-nf["start"] // MiB) * MiB; end = start + mb * MiB - 1
            flag = ""; fsv = nf["fs"]; mount = nf["mount"]
            if fsv == "biosgrub": flag = "bios_grub"; fsv = "none"; mount = ""
            elif mount == "/boot/efi": flag = "esp"; fsv = "fat32"
            if fsv == "swap": mount = mount or "swap"
            self.nextid += 1; S["plan"]["create"].append({"id": self.nextid, "start": start, "end": end, "fs": fsv, "mount": mount, "flag": flag}); S["newform"] = None; self.refresh_manual()
        bb = self.box(False, 8); bb.pack_start(self.button(self.t("create"), ok), False, False, 0); bb.pack_start(self.button(self.t("cancel"), lambda: (S.__setitem__("newform", None), self.refresh_manual()), "btn ghost"), False, False, 0)
        f.pack_start(bb, False, False, 0); b.pack_start(f, False, False, 0)

    def disk_ok(self):
        S = self.S; m = S["mode"]
        if not self.DISKS or not S["disk"]: return False
        if S["encrypt"] and len(S["luks_pass"]) < 4: return False
        if m == "erase": return True
        if not S["L"]: return False
        if m == "alongside": return bool(S["shrink"]) and S["alloc"] >= 10
        if m == "free": return S["free"] >= 0 and S["alloc"] >= 10
        if m == "manual": return not self.plan_errors()
        return False

    # ---- region / account / look
    def pg_region(self):
        outer, body = self.page(self.t("h_region"), self.t("d_region"))
        r = self.box(False, 16)
        c1 = self.box(True, 4); c1.pack_start(self.lab(self.t("tz"), "dim"), False, False, 0)
        e = Gtk.Entry(); e.set_text(self.S["timezone"]); e.connect("changed", lambda w: self.S.__setitem__("timezone", w.get_text()))
        comp = Gtk.EntryCompletion(); st = Gtk.ListStore(str)
        for z in self.INFO.get("timezones", []): st.append([z])
        comp.set_model(st); comp.set_text_column(0); comp.set_inline_completion(True); comp.set_minimum_key_length(1); e.set_completion(comp); c1.pack_start(e, False, False, 0)
        c2 = self.box(True, 4); c2.pack_start(self.lab(self.t("kb"), "dim"), False, False, 0)
        c2.pack_start(self.combo([(l[0], l[1]) for l in LAYOUTS], self.S["layout"] if any(l[0] == self.S["layout"] for l in LAYOUTS) else "us", lambda v: self.S.__setitem__("layout", v)), False, False, 0)
        r.pack_start(c1, True, True, 0); r.pack_start(c2, True, True, 0); body.pack_start(r, False, False, 0); return outer

    def auto_user(self, n):
        import unicodedata, re
        s = unicodedata.normalize("NFKD", n.lower()); s = re.sub(r"[^a-z0-9_-]", "", s); s = re.sub(r"^[^a-z_]+", "", s); return s[:30]

    def user_ok(self):
        import re
        S = self.S
        return bool(re.match(r"^[a-z_][a-z0-9_-]{0,30}$", S["username"]) and re.match(r"^[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?$", S["hostname"]) and S["password"] and S["password"] == S["pw2"] and S["fullname"].strip())

    def user_errors(self):
        import re
        S = self.S
        chk = {"username": (re.match(r"^[a-z_][a-z0-9_-]{0,30}$", S["username"]), "e_un"), "hostname": (re.match(r"^[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?$", S["hostname"]), "e_hn"),
               "password": (S["password"], "e_pw"), "pw2": (S["password"] == S["pw2"], "e_pw2"), "fullname": (S["fullname"].strip(), "e_pw")}
        for k, (ok, msg) in chk.items():
            e = self.uent.get(k); lb = self.uerr.get(k)
            if e is None: continue
            (e.get_style_context().remove_class if ok else e.get_style_context().add_class)("bad"); lb.set_text("" if ok else self.t(msg) if k != "fullname" else "")

    def pg_user(self):
        S = self.S; outer, body = self.page(self.t("h_user"), self.t("d_user")); self.uent = {}; self.uerr = {}
        def field(key, label, pw=False):
            c = self.box(True, 3); c.pack_start(self.lab(label, "dim"), False, False, 0); e = Gtk.Entry(); e.set_text(S[key]); e.set_visibility(not pw); e.set_hexpand(True)
            def ch(w):
                S[key] = w.get_text()
                if key == "fullname" and not S["user_touched"]: S["username"] = self.auto_user(S["fullname"]); self.uent["username"].set_text(S["username"])
                if key == "username": S["user_touched"] = True
                if key == "password": self.meter()
                self.update_nav()
            e.connect("changed", ch); c.pack_start(e, False, False, 0); er = self.lab("", "err"); c.pack_start(er, False, False, 0); self.uent[key] = e; self.uerr[key] = er; return c
        for pair in (("fullname", "username"), ("hostname",), ("password", "pw2")):
            r = self.box(False, 16)
            for k in pair: r.pack_start(field(k, {"fullname": self.t("fn"), "username": self.t("un"), "hostname": self.t("hn"), "password": self.t("pw"), "pw2": self.t("pw2")}[k], k in ("password", "pw2")), True, True, 0)
            body.pack_start(r, False, False, 0)
        self.pm = Gtk.ProgressBar(); body.pack_start(self.pm, False, False, 0); return outer

    def meter(self):
        p = self.S["password"]; s = 0
        import re
        if len(p) >= 6: s += 1
        if len(p) >= 10: s += 1
        if re.search("[A-Z]", p) and re.search("[a-z]", p): s += 1
        if re.search(r"\d", p): s += 1
        if re.search("[^A-Za-z0-9]", p): s += 1
        self.pm.set_fraction(s / 5.0)

    def pg_look(self):
        outer, body = self.page(self.t("h_look"), self.t("d_look"))
        for key, k in (("fancy_animations", "fancy"), ("sidebar_pinned", "pin"), ("light_mode", "light")):
            body.pack_start(self.row(self.t(k), self.t(k + "_d"), self.switch(self.S["choices"][key], lambda on, key=key: self.S["choices"].__setitem__(key, on))), False, False, 0)
        return outer

    # ---- summary
    def pg_sum(self):
        outer, body = self.page(self.t("h_sum"), self.t("d_sum")); self.sum_body = body; return outer

    def actions(self):
        S = self.S; m = S["mode"]; d = next((x for x in self.DISKS if x["dev"] == S["disk"]), {}); A = []
        f = lambda k, *a: (lambda s: [s := s.replace("%s", str(x), 1) for x in a] and s or s)(self.t(k))
        def fm(k, *a):
            s = self.t(k)
            for x in a: s = s.replace("%s", str(x), 1)
            return s
        if m == "erase": A.append((fm("a_erase", "%s (%s)" % (d.get("model", ""), S["disk"])), True))
        if m == "alongside":
            p = next(x for x in self.parts() if x["dev"] == S["shrink"]); A.append((fm("a_shrink", "%s (%s)" % (p.get("os") or p["dev"], p["dev"]), "%d GB" % S["alloc"]), False)); A.append((fm("a_new", "LMG OS", "%d GB" % S["alloc"], "/"), False))
        if m == "free": A.append((fm("a_new", "LMG OS", "%d GB" % S["alloc"], "/"), False))
        if m == "manual":
            for x in S["plan"]["del"]: A.append((fm("a_del", x), True))
            for c in S["plan"]["create"]: A.append((fm("a_new", "BIOS" if c["flag"] == "bios_grub" else c["fs"], fmt(c["end"] - c["start"] + 1), self.mname(c["mount"]) or "-"), False))
            for dev, u in S["plan"]["use"].items():
                if u["mount"]: A.append((fm("a_fmt", dev, u["fs"]) if u["format"] else fm("a_use", dev, self.mname(u["mount"])), u["format"]))
        if m != "erase": A.append((self.t("a_boot"), False))
        if self.INFO.get("variant") == "net": A.append((self.t("net_total") + ": " + fmt(self.net_total()), False))
        return A

    def summary(self):
        S = self.S; b = self.sum_body; self.clear(b); m = S["mode"]; d = next((x for x in self.DISKS if x["dev"] == S["disk"]), {}); L = next((l for l in LANGS if l[0] == S["langId"]), None)
        rows = [(self.t("s_mode"), self.t("m_" + m)), (self.t("s_lang2"), L[1] if L else S["lang"]), (self.t("s_disk2"), "%s · %s (%s)" % (d.get("model", ""), fmt(d.get("size", 0)), S["disk"])), (self.t("s_enc"), self.t("on") if S["encrypt"] else self.t("off")),
                (self.t("s_tz"), S["timezone"] or "UTC"), (self.t("s_kb"), S["layout"]), (self.t("s_acc"), "%s (%s)" % (S["fullname"], S["username"])), (self.t("s_pc"), S["hostname"])]
        if self.INFO.get("variant") == "net": rows.append((self.t("s_dl"), fmt(self.net_total())))
        card = self.box(True, 4, "card"); card.set_margin_bottom(4)
        for k, v in rows:
            r = self.box(False, 10); r.pack_start(self.lab(k, "dim", False), False, False, 0); r.pack_start(self.lab(v, "rowt"), False, False, 0); card.pack_start(r, False, False, 0)
        b.pack_start(card, False, False, 0); b.pack_start(self.lab(self.t("s_acts"), "dim"), False, False, 0)
        ac = self.box(True, 3, "card")
        for txt, bad in self.actions(): ac.pack_start(self.lab("• " + txt, "bad" if bad else None), False, False, 0)
        b.pack_start(ac, False, False, 0)
        nm = "%s (%s)" % (d.get("model", ""), S["disk"]); w = self.box(True, 0, "warn")
        w.pack_start(self.lab(self.t("warn_erase" if m == "erase" else "warn_manual" if m == "manual" else "warn_alongside").replace("%s", nm)), False, False, 0); b.pack_start(w, False, False, 0)
        cb = Gtk.CheckButton(label=self.t("understand")); cb.set_active(S["ok"]); cb.connect("toggled", lambda x: (S.__setitem__("ok", x.get_active()), self.update_nav())); b.pack_start(cb, False, False, 4)
        b.show_all()

    # ---- install
    def pg_ins(self):
        outer = self.box(True, 12); outer.set_margin_start(18)
        self.ins_stack = Gtk.Stack(); outer.pack_start(self.ins_stack, True, True, 0)
        run = self.box(True, 14); run.set_valign(Gtk.Align.CENTER); run.pack_start(self.lab(self.t("h_ins"), "h1", True, 0.5), False, False, 0); run.pack_start(self.lab(self.t("d_ins"), "sub", True, 0.5), False, False, 0)
        mid = self.box(False, 40); mid.set_halign(Gtk.Align.CENTER)
        self.ring = Gtk.DrawingArea(); self.ring.set_size_request(240, 240); self.ring.connect("draw", self.draw_ring); self.pct = 0; mid.pack_start(self.ring, False, False, 0)
        self.tasks = self.box(True, 6); mid.pack_start(self.tasks, False, False, 0); run.pack_start(mid, False, False, 0)
        self.detail = self.lab("", "dim", True, 0.5); run.pack_start(self.detail, False, False, 0)
        self.tip = self.lab("", "sub", True, 0.5); run.pack_start(self.tip, False, False, 6)
        self.ins_stack.add_named(run, "run"); self.donebox = self.box(True, 14); self.donebox.set_valign(Gtk.Align.CENTER); self.ins_stack.add_named(self.donebox, "done"); return outer

    def draw_ring(self, w, cr):
        W = w.get_allocated_width(); H = w.get_allocated_height(); r = min(W, H) / 2 - 12; cx, cy = W / 2, H / 2
        cr.set_line_width(10); cr.set_line_cap(cairo.LINE_CAP_ROUND); cr.set_source_rgba(1, 1, 1, .1); cr.arc(cx, cy, r, 0, 2 * math.pi); cr.stroke()
        g = cairo.LinearGradient(cx - r, cy, cx + r, cy); g.add_color_stop_rgb(0, .12, .56, 1); g.add_color_stop_rgb(1, 0, .82, 1); cr.set_source(g)
        cr.arc(cx, cy, r, -math.pi / 2, -math.pi / 2 + 2 * math.pi * self.pct / 100.0); cr.stroke()
        cr.set_source_rgb(.91, .95, 1); cr.select_font_face("sans", 0, 1); cr.set_font_size(44); txt = "%d%%" % self.pct; ex = cr.text_extents(txt); cr.move_to(cx - ex.width / 2, cy + ex.height / 2); cr.show_text(txt); return False

    def config(self):
        S = self.S; m = S["mode"]
        c = {"mode": m, "disk": S["disk"], "encrypt": S["encrypt"], "luks_pass": S["luks_pass"], "hostname": S["hostname"], "username": S["username"], "fullname": S["fullname"], "password": S["password"],
             "lang": S["lang"], "locale": S["locale"], "timezone": S["timezone"] or "UTC", "layout": S["layout"], "choices": S["choices"]}
        if self.INFO.get("variant") == "net": c["net"] = {"base_url": S["net"]["base"], "skip": [k for k, v in S["net"]["skip"].items() if v]}
        if m == "alongside": c["shrink_dev"] = S["shrink"]; c["lmg_size"] = S["alloc"] * GiB
        if m == "free": f = self.frees()[S["free"]]; c["free_start"] = f["start"]; c["free_end"] = f["end"]; c["lmg_size"] = S["alloc"] * GiB
        if m == "manual":
            c["plan"] = {"delete": S["plan"]["del"], "use": [{"dev": d, "mount": u["mount"], "format": bool(u["format"]), "fs": u["fs"]} for d, u in S["plan"]["use"].items() if u["mount"]],
                         "create": [{"start": x["start"], "end": x["end"], "fs": x["fs"], "mount": x["mount"], "flag": x["flag"], "label": "BIOS" if x["flag"] == "bios_grub" else "EFI" if x["flag"] == "esp" else ("lmg-root" if x["mount"] == "/" else "")} for x in S["plan"]["create"]]}
        return c

    STEPS = ["partition", "format", "copy", "configure", "initramfs", "bootloader", "finish"]

    def start_install(self):
        self.cur = ORDER.index("ins"); self.show(self.cur)
        ST = ["download" if (k == "copy" and self.INFO.get("variant") == "net") else k for k in self.STEPS]; self.ST = ST
        self.clear(self.tasks); self.tl = {}
        for k in ST:
            r = self.box(False, 10); dot = self.lab("○", "dim", False); lb = self.lab(self.t("t_" + k), "dim"); r.pack_start(dot, False, False, 0); r.pack_start(lb, False, False, 0); self.tasks.pack_start(r, False, False, 0); self.tl[k] = (dot, lb)
        self.tasks.show_all(); self.ins_stack.set_visible_child_name("run")
        def done(r):
            if not r.get("ok"): self.fail(r.get("error", "?")); return
            self.tips = self.t("tips"); self.tipi = 0; self.tip.set_text(self.tips[0]); GLib.timeout_add_seconds(7, self.next_tip); GLib.timeout_add(700, self.poll)
        self.bg(lambda: self.post("/api/install", self.config()), done)

    def next_tip(self):
        self.tipi = (self.tipi + 1) % len(self.tips); self.tip.set_text(self.tips[self.tipi]); return True

    def poll(self):
        def got(s):
            if "error" in s and "pct" not in s: return
            self.pct = s["pct"]; self.ring.queue_draw(); self.detail.set_text(s.get("text", ""))
            idx = max(0, self.ST.index(s["key"]) if s["key"] in self.ST else 0)
            for i, k in enumerate(self.ST):
                dot, lb = self.tl[k]; dot.set_text("✔" if i < idx else "●" if i == idx else "○")
                for c in ("ok", "dim"): dot.get_style_context().remove_class(c)
                dot.get_style_context().add_class("ok" if i < idx else "dim")
                lb.get_style_context().remove_class("dim"); (lb.get_style_context().add_class)("dim" if i > idx else "rowt")
            if s.get("done"): self.finished(s)
        self.bg(lambda: self.get("/api/status"), got); return not getattr(self, "_fin", False)

    def finished(self, s):
        if getattr(self, "_fin", False): return
        self._fin = True; self.clear(self.donebox)
        if s.get("ok"):
            self.donebox.pack_start(self.lab("🎉", "h1", True, 0.5), False, False, 0); self.donebox.pack_start(self.lab(self.t("h_done"), "h1", True, 0.5), False, False, 0); self.donebox.pack_start(self.lab(self.t("d_done"), "sub", True, 0.5), False, False, 0)
            r = self.box(False, 12); r.set_halign(Gtk.Align.CENTER); r.pack_start(self.button(self.t("restart"), lambda: self.post("/api/reboot", {})), False, False, 0); r.pack_start(self.button(self.t("poweroff"), lambda: self.post("/api/poweroff", {}), "btn ghost"), False, False, 0); self.donebox.pack_start(r, False, False, 0)
        else: self.fail(s.get("error", "?"), True)
        self.donebox.show_all(); self.ins_stack.set_visible_child_name("done")

    def fail(self, msg, internal=False):
        self._fin = True; self.clear(self.donebox)
        self.donebox.pack_start(self.lab("⚠️", "h1", True, 0.5), False, False, 0); self.donebox.pack_start(self.lab(self.t("h_fail"), "h1", True, 0.5), False, False, 0); self.donebox.pack_start(self.lab(self.t("d_fail"), "sub", True, 0.5), False, False, 0)
        w = self.box(True, 0, "warn"); w.pack_start(self.lab(msg), False, False, 0); self.donebox.pack_start(w, False, False, 0)
        r = self.box(False, 12); r.set_halign(Gtk.Align.CENTER); r.pack_start(self.button(self.t("retry"), self.retry), False, False, 0); r.pack_start(self.button(self.t("poweroff"), lambda: self.post("/api/poweroff", {}), "btn ghost"), False, False, 0)
        self.donebox.pack_start(r, False, False, 0); self.donebox.show_all(); self.ins_stack.set_visible_child_name("done")

    def retry(self):
        S = self.S; self._fin = False; S["ok"] = False; self.DISKS = self.get("/api/disks"); S["L"] = None; S["disk"] = ""; S["plan"] = {"del": [], "use": {}, "create": []}; self.build(); self.show(ORDER.index("disk"))


def main():
    app = App(); app.run(); app.srv.stop()
    return 0 if app.srv.ready else 3


if __name__ == "__main__":
    rc = main(); sys.stdout.flush(); os._exit(rc)
