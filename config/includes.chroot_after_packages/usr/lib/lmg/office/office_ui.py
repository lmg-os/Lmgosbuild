"""Minesword Office window: start screen (what do you want to make), project menu, and the first-run page that downloads the engine."""
import os, subprocess, sys, threading
sys.path.insert(0, "/usr/lib/lmg"); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, GLib
import office_core as O

try:
    from lmgcommon import admin_cmd, stream_cmd, current_language
    FA = current_language() == "fa"
except Exception:                                            # tests / running outside the system
    FA = False
    def admin_cmd(*a): return ["pkexec", "/usr/lib/lmg/bin/lmg-helper"] + list(a)
    def stream_cmd(cmd, on_line, on_done):
        def work():
            p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            for l in p.stdout: GLib.idle_add(on_line, l.rstrip("\n"))
            p.wait(); GLib.idle_add(on_done, p.returncode)
        threading.Thread(target=work, daemon=True).start()

def L(en, fa): return fa if FA else en
def nm(a): return a["fa"] if FA else a["en"]
def desc(a): return a["d_fa"] if FA else a["d_en"]

CSS = """
window.mo { background: #0b1220; }
.mo label { color: #e5ecf6; }
.mo .sub { color: #8fa3bf; }
.mo .title { font-size: 30px; font-weight: 800; }
.mo .ask { font-size: 20px; font-weight: 600; }
.mo .tile { background: #121c30; border: 1px solid #1f2d48; border-radius: 18px; padding: 18px 14px; box-shadow: none; background-image: none; }
.mo .tile:hover { background: #17243d; border-color: #3b82f6; }
.mo .tile .tname { font-size: 17px; font-weight: 700; }
.mo .tile .like { font-size: 11px; color: #6f86a6; }
.mo .row { background: #121c30; border-radius: 12px; padding: 10px 14px; margin: 3px 0; }
row:selected .row, .mo row:hover .row { background: #1a2a48; }
.mo list, .mo row { background: transparent; }
.mo .primary { background-image: linear-gradient(135deg, #2563eb, #14b8a6); color: white; border: none; border-radius: 12px; padding: 10px 22px; font-weight: 700; box-shadow: none; }
.mo .primary label { color: white; }
.mo .ghost { background: #121c30; background-image: none; border: 1px solid #1f2d48; border-radius: 12px; padding: 8px 16px; box-shadow: none; }
.mo .ghost:hover { border-color: #3b82f6; }
.mo entry { background: #0b1220; color: #e5ecf6; border: 1px solid #2a3b5c; border-radius: 10px; padding: 8px 10px; }
.mo progressbar trough { min-height: 14px; border-radius: 8px; background: #121c30; border: 1px solid #1f2d48; }
.mo progressbar progress { min-height: 14px; border-radius: 8px; background-image: linear-gradient(90deg, #2563eb, #14b8a6); border: none; }
.mo .err { color: #fb7185; }
%s
""" % "\n".join(".mo .tile-%s { border-top: 4px solid %s; }" % (a["id"], a["color"]) for a in O.APPS)

def icon(name, size):
    img = Gtk.Image.new_from_icon_name(name, Gtk.IconSize.DIALOG); img.set_pixel_size(size); return img

def lbl(text, cls=None, wrap=False, xalign=0.5):
    l = Gtk.Label(label=text); l.set_xalign(xalign); l.set_line_wrap(wrap); l.set_justify(Gtk.Justification.CENTER)
    if cls: l.get_style_context().add_class(cls)
    return l

class Hub(Gtk.Window):
    def __init__(self, after=None):
        super().__init__(title="Minesword Office"); self.set_default_size(960, 660); self.set_position(Gtk.WindowPosition.CENTER)
        self.get_style_context().add_class("mo"); self.set_icon_name("minesword-office"); self.pending = after
        prov = Gtk.CssProvider(); prov.load_from_data(CSS.encode()); Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.stack = Gtk.Stack(); self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE); self.add(self.stack)
        self.connect("destroy", Gtk.main_quit)
        self.stack.add_named(self.build_install(), "install"); self.stack.add_named(self.build_home(), "home"); self.app_holder = Gtk.Box(); self.stack.add_named(self.app_holder, "app")
        self.show_all()
        if self.pending and not O.installed(): self.stack.set_visible_child_name("install")
        else: self.stack.set_visible_child_name("home"); self.run_pending()

    # ----- first run: download the engine -----
    def build_install(self):
        b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14); b.set_valign(Gtk.Align.CENTER); b.set_halign(Gtk.Align.CENTER); b.set_size_request(520, -1)
        b.pack_start(icon("minesword-office", 120), False, False, 0)
        b.pack_start(lbl("Minesword Office", "title"), False, False, 0)
        self.inst_text = lbl(L("Minesword Office needs its office engine (about %d MB). It is downloaded only once, then everything works offline." % O.APPROX_MB,
                               "ماین‌سورد آفیس برای کار کردن به موتور آفیس خود (حدود %d مگابایت) نیاز دارد. فقط یک بار دانلود می‌شود و بعد از آن بدون اینترنت کار می‌کند." % O.APPROX_MB), "sub", True)
        b.pack_start(self.inst_text, False, False, 0)
        self.bar = Gtk.ProgressBar(); self.bar.set_show_text(True); b.pack_start(self.bar, False, False, 6)
        self.inst_state = lbl("", "sub", True); b.pack_start(self.inst_state, False, False, 0)
        self.inst_err = lbl("", "err", True); b.pack_start(self.inst_err, False, False, 0)
        self.btn = Gtk.Button(label=L("Download and install", "دانلود و نصب")); self.btn.get_style_context().add_class("primary"); self.btn.set_halign(Gtk.Align.CENTER)
        self.btn.connect("clicked", lambda *_: self.start_install()); b.pack_start(self.btn, False, False, 0)
        return b

    def start_install(self):
        self.btn.set_sensitive(False); self.inst_err.set_text(""); self.bar.set_fraction(0); self.bar.set_text("0%")
        self.failed = None
        def on_line(l):
            if l.startswith("PCT "):
                p = l.split(" ", 2); n = int(p[1]); self.bar.set_fraction(n / 100); self.bar.set_text("%d%%" % n)
                self.inst_state.set_text(L("Downloading...", "در حال دانلود...") if n < 60 else L("Installing...", "در حال نصب..."))
            elif l.startswith("ERR "): self.failed = l[4:]
        def on_done(rc):
            self.btn.set_sensitive(True)
            if rc == 0 and O.installed():
                O.tune_profile(); self.bar.set_fraction(1); self.bar.set_text("100%"); self.stack.set_visible_child_name("home"); self.run_pending()
            else:
                self.inst_err.set_text(L("Could not download the engine. Check the internet connection and try again.", "دانلود موتور انجام نشد. اتصال اینترنت را بررسی و دوباره تلاش کنید.") if not self.failed or rc == 126 or rc == 127 else self.failed)
                self.btn.set_label(L("Try again", "تلاش دوباره"))
        stream_cmd(admin_cmd("office-install"), on_line, on_done)

    # ----- opening things -----
    def run_pending(self):
        a, self.pending = self.pending, None
        if a: self.open_it(*a)

    def open_it(self, path=None, app=None):
        if not O.installed():
            self.pending = (path, app); self.stack.set_visible_child_name("install"); return
        O.tune_profile()
        if path: O.add_recent(path)
        subprocess.Popen(O.launch_cmd(path, app), start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        GLib.timeout_add(900, lambda: (self.destroy(), False)[1])

    # ----- start screen -----
    def build_home(self):
        b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10); b.set_border_width(28)
        head = Gtk.Box(spacing=14); head.set_halign(Gtk.Align.CENTER); head.pack_start(icon("minesword-office", 64), False, False, 0)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); col.pack_start(lbl("Minesword Office", "title", xalign=0), False, False, 0)
        col.pack_start(lbl(L("What do you want to make today?", "امروز می‌خواهید چه چیزی بسازید؟"), "ask", xalign=0), False, False, 0); head.pack_start(col, False, False, 0)
        b.pack_start(head, False, False, 6)
        fb = Gtk.FlowBox(); fb.set_selection_mode(Gtk.SelectionMode.NONE); fb.set_max_children_per_line(4); fb.set_min_children_per_line(2); fb.set_homogeneous(True)
        fb.set_row_spacing(14); fb.set_column_spacing(14); fb.set_valign(Gtk.Align.START)
        for a in O.APPS:
            t = Gtk.Button(); t.set_relief(Gtk.ReliefStyle.NONE); c = t.get_style_context(); c.add_class("tile"); c.add_class("tile-" + a["id"])
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4); v.pack_start(icon("minesword-office-" + a["id"], 56), False, False, 4)
            v.pack_start(lbl(nm(a), "tname"), False, False, 0); v.pack_start(lbl(desc(a), "sub", True), False, False, 0)
            v.pack_start(lbl(L("Like %s", "مثل %s") % a["like"], "like"), False, False, 0); t.add(v)
            t.connect("clicked", lambda _b, a=a: self.show_app(a)); fb.add(t)
        b.pack_start(fb, True, True, 6)
        b.pack_start(lbl(L("Recent projects", "پروژه‌های اخیر"), "ask", xalign=0), False, False, 2)
        self.recent_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); b.pack_start(self.recent_box, False, False, 0)
        bt = Gtk.Button(label=L("Open a file...", "باز کردن یک فایل...")); bt.get_style_context().add_class("ghost"); bt.set_halign(Gtk.Align.START)
        bt.connect("clicked", lambda *_: self.pick_file(None)); b.pack_start(bt, False, False, 4)
        self.fill_recent(); return b

    def fill_recent(self):
        for c in self.recent_box.get_children(): self.recent_box.remove(c)
        items = O.projects()[:4]
        if not items: self.recent_box.pack_start(lbl(L("Nothing yet. Pick something above to start.", "هنوز چیزی نیست. یکی از موارد بالا را برای شروع انتخاب کنید."), "sub", xalign=0), False, False, 0)
        for i in items: self.recent_box.pack_start(self.project_row(i), False, False, 0)
        self.recent_box.show_all()

    def project_row(self, i):
        a = O.BY_ID[i["app"]]; bt = Gtk.Button(); bt.set_relief(Gtk.ReliefStyle.NONE); r = Gtk.Box(spacing=12); r.get_style_context().add_class("row")
        r.pack_start(icon("minesword-office-" + a["id"], 32), False, False, 0)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); col.pack_start(lbl(os.path.splitext(os.path.basename(i["path"]))[0], xalign=0), False, False, 0)
        col.pack_start(lbl(os.path.dirname(i["path"]).replace(os.path.expanduser("~"), "~"), "sub", xalign=0), False, False, 0); r.pack_start(col, True, True, 0)
        r.pack_end(lbl(O.ago(i["time"], fa=FA), "sub"), False, False, 0); bt.add(r)
        bt.connect("clicked", lambda *_: self.open_it(i["path"], i["app"])); return bt

    # ----- project menu of one app -----
    def show_app(self, a):
        for c in self.app_holder.get_children(): self.app_holder.remove(c)
        b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10); b.set_border_width(28); b.set_hexpand(True)
        top = Gtk.Box(spacing=12); back = Gtk.Button(label=L("< Back", "< بازگشت")); back.get_style_context().add_class("ghost")
        back.connect("clicked", lambda *_: (self.fill_recent(), self.stack.set_visible_child_name("home"))); top.pack_start(back, False, False, 0)
        top.pack_start(icon("minesword-office-" + a["id"], 44), False, False, 0); top.pack_start(lbl(nm(a), "title", xalign=0), False, False, 0); b.pack_start(top, False, False, 0)
        new = Gtk.Box(spacing=10); self.name_e = Gtk.Entry(); self.name_e.set_placeholder_text(L("Name of the new project", "نام پروژه‌ی جدید")); self.name_e.set_hexpand(True)
        mk = Gtk.Button(label=L("+ New project", "+ پروژه جدید")); mk.get_style_context().add_class("primary")
        def create(*_):
            if a["id"] == "pdf": return self.pick_file(a)
            if a["id"] == "base": return self.open_it(None, "base")
            self.open_it(O.new_project(a["id"], self.name_e.get_text() or L("Untitled", "بدون عنوان")), a["id"])
        mk.connect("clicked", create); self.name_e.connect("activate", create)
        if a["id"] == "pdf": mk.set_label(L("Open a PDF...", "باز کردن PDF..."))
        elif a["id"] == "base": mk.set_label(L("+ New database", "+ پایگاه داده جدید"))
        else: new.pack_start(self.name_e, True, True, 0)
        new.pack_start(mk, False, False, 0); b.pack_start(new, False, False, 4)
        b.pack_start(lbl(L("Previous projects", "پروژه‌های قبلی"), "ask", xalign=0), False, False, 2)
        sw = Gtk.ScrolledWindow(); sw.set_vexpand(True); lb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); sw.add(lb); b.pack_start(sw, True, True, 0)
        items = O.projects(a["id"])
        if not items: lb.pack_start(lbl(L("No projects yet.", "هنوز پروژه‌ای نیست."), "sub", xalign=0), False, False, 0)
        for i in items: lb.pack_start(self.project_row(i), False, False, 0)
        of = Gtk.Button(label=L("Open another file...", "باز کردن فایل دیگر...")); of.get_style_context().add_class("ghost"); of.set_halign(Gtk.Align.START)
        of.connect("clicked", lambda *_: self.pick_file(a)); b.pack_start(of, False, False, 0)
        self.app_holder.pack_start(b, True, True, 0); self.app_holder.show_all(); self.stack.set_visible_child_name("app")

    def pick_file(self, a):
        d = Gtk.FileChooserDialog(title=L("Open", "باز کردن"), transient_for=self, action=Gtk.FileChooserAction.OPEN)
        d.add_buttons(L("Cancel", "لغو"), Gtk.ResponseType.CANCEL, L("Open", "باز کردن"), Gtk.ResponseType.OK)
        d.set_current_folder(O.DOCS if os.path.isdir(O.DOCS) else os.path.expanduser("~"))
        f = Gtk.FileFilter(); f.set_name(L("Office files", "فایل‌های آفیس"))
        exts = [a["ext"]] if a else list(O.OWN_EXT) + list(O.FOREIGN)
        if a and a["id"] != "pdf": exts += [e for e, k in O.FOREIGN.items() if k == a["id"]]
        for e in exts: f.add_pattern("*" + e)
        d.add_filter(f)
        if d.run() == Gtk.ResponseType.OK: p = d.get_filename(); d.destroy(); self.open_it(p, O.app_for(p) or (a["id"] if a else "doc"))
        else: d.destroy()

def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv); after = None
    try: O.register_user()
    except Exception: pass
    if "--register" in argv: return 0
    if "--open" in argv:
        p = os.path.abspath(argv[argv.index("--open") + 1]); app = O.app_for(p)
        if not app: print("Minesword Office cannot open this kind of file."); return 2
        if O.installed():                                              # double-click on a file: no hub window, straight into the document
            O.tune_profile(); O.add_recent(p); os.execvp(O.launch_cmd(p, app)[0], O.launch_cmd(p, app))
        after = (p, app)
    elif "--new" in argv:
        app = argv[argv.index("--new") + 1]
        if app in O.BY_ID: after = (None, app) if app in ("base", "pdf") else (O.new_project(app, L("Untitled", "بدون عنوان")), app)
    Hub(after); Gtk.main(); return 0

if __name__ == "__main__": sys.exit(main())
