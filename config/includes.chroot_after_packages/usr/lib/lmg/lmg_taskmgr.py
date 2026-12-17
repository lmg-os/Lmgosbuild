#!/usr/bin/python3
"""LMG Task Manager: its own app (Ctrl+Shift+Esc). Processes (CPU, memory, disk), Performance (live graphs) and Startup programs."""
import os, signal, sys
sys.path.insert(0, "/usr/lib/lmg"); sys.path.insert(0, "/usr/lib/lmg/modules")
from lmgcommon import *
from settings_more import L
import taskmgr_data as T
from gi.repository import GObject

BLUE = (0.12, 0.62, 1.0); CYAN = (0.0, 0.9, 1.0); PINK = (1.0, 0.35, 0.6); GREEN = (0.2, 0.9, 0.55)

def heat(pct):
    """Column background like the Windows Task Manager: the busier, the bluer."""
    c = Gdk.RGBA(); c.red, c.green, c.blue = BLUE; c.alpha = max(0.0, min(0.55, pct / 100.0 * 0.9)); return c

class Graph(Gtk.DrawingArea):
    """One live graph: the last minute, filled line(s), grid. series: list of (values, color); fixed_max: 100 for percentages."""
    def __init__(self, fixed_max=None):
        super().__init__(); self.set_size_request(-1, 230); self.series = []; self.fixed_max = fixed_max; self.unit = lambda v: "%.0f%%" % v
        self.connect("draw", self.on_draw)
    def set_data(self, series): self.series = series; self.queue_draw()
    def on_draw(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        cr.set_source_rgba(0.04, 0.09, 0.18, 0.9); cr.rectangle(0, 0, W, H); cr.fill()
        cr.set_source_rgba(0.2, 0.6, 1, 0.18); cr.set_line_width(1)
        for i in range(1, 10):
            x = W * i / 10.0; cr.move_to(x, 0); cr.line_to(x, H)
        for i in range(1, 5):
            y = H * i / 5.0; cr.move_to(0, y); cr.line_to(W, y)
        cr.stroke()
        mx = self.fixed_max or max([max(v) for v, _c in self.series] + [1.0]) * 1.15
        for vals, col in self.series:
            n = len(vals)
            if n < 2: continue
            pts = [(W * i / (n - 1.0), H - H * min(v, mx) / mx) for i, v in enumerate(vals)]
            cr.move_to(pts[0][0], H)
            for x, y in pts: cr.line_to(x, y)
            cr.line_to(W, H); cr.close_path(); cr.set_source_rgba(col[0], col[1], col[2], 0.22); cr.fill()
            cr.move_to(*pts[0])
            for x, y in pts[1:]: cr.line_to(x, y)
            cr.set_source_rgba(col[0], col[1], col[2], 1); cr.set_line_width(2); cr.stroke()
        cr.set_source_rgba(1, 1, 1, 0.65); cr.set_font_size(12); cr.move_to(6, 15); cr.show_text(self.unit(mx))
        cr.move_to(W - 62, H - 6); cr.show_text(L("60 seconds", "۶۰ ثانیه"))
        return False

class Win(Gtk.Window):
    def __init__(self):
        super().__init__(title=L("LMG Task Manager", "مدیر وظایف LMG")); self.set_default_size(1000, 680); self.set_icon_name("lmg-taskmgr")
        self.sampler = T.Sampler(); self.all_users = False; self.query = ""; self.rows = {}; self.pgraph = {}
        self.nb = Gtk.Notebook(); self.add(self.nb)
        self.nb.append_page(self.build_processes(), Gtk.Label(label=L("Processes", "پردازش‌ها")))
        self.nb.append_page(self.build_performance(), Gtk.Label(label=L("Performance", "کارایی")))
        self.nb.append_page(self.build_startup(), Gtk.Label(label=L("Startup", "برنامه‌های شروع")))
        self.nb.connect("switch-page", lambda nb, pg, i: GLib.idle_add(self.tick, True))
        scrollable_window(self); self.show_all(); self.tick(True); self.timer = GLib.timeout_add_seconds(1, self.tick)
        self.connect("destroy", lambda *_: (GLib.source_remove(self.timer), Gtk.main_quit()))

    # ---------------- processes ----------------
    def build_processes(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8); box.set_border_width(12)
        top = Gtk.Box(spacing=10)
        self.search = Gtk.SearchEntry(placeholder_text=L("Search programs", "جستجوی برنامه‌ها")); self.search.connect("search-changed", self.on_search)
        top.pack_start(self.search, True, True, 0)
        self.allbox = Gtk.CheckButton(label=L("All users' processes", "پردازش‌های همهٔ کاربران")); self.allbox.connect("toggled", self.on_all); top.pack_start(self.allbox, False, False, 0)
        self.end = Gtk.Button(label=L("End task", "پایان کار")); self.end.get_style_context().add_class("destructive-action"); self.end.set_sensitive(False)
        self.end.connect("clicked", self.end_task); top.pack_start(self.end, False, False, 0)
        box.pack_start(top, False, False, 0)
        self.sumbar = Gtk.Label(label="", xalign=0); self.sumbar.get_style_context().add_class("lmg-title"); box.pack_start(self.sumbar, False, False, 0)
        # name, cpu text, mem text, disk text, cpu%, mem bytes, disk Bps, pids, locked, cpu heat, mem heat
        self.store = Gtk.ListStore(str, str, str, str, float, GObject.TYPE_INT64, float, object, bool, float, float)
        self.filt = self.store.filter_new(); self.filt.set_visible_func(lambda m, it, d: (not self.query) or self.query in (m[it][0] or "").lower())
        self.sortm = Gtk.TreeModelSort(model=self.filt); self.sortm.set_sort_column_id(4, Gtk.SortType.DESCENDING)
        tv = Gtk.TreeView(model=self.sortm); self.tv = tv; tv.set_enable_search(False)
        cols = ((L("Name", "نام"), 0, None, 0), ("CPU", 1, 4, 9), (L("Memory", "حافظه"), 2, 5, 10), (L("Disk", "دیسک"), 3, 6, 9))
        for title, col, sort, heatcol in cols:
            r = Gtk.CellRendererText()
            if col: r.set_property("xalign", 1.0)
            c = Gtk.TreeViewColumn(title, r, text=col); c.set_expand(col == 0); c.set_resizable(True); c.set_min_width(110 if col else 260)
            if col: c.set_alignment(1.0); c.add_attribute(r, "cell-background-rgba", -1)
            c.set_sort_column_id(sort if sort is not None else 0)
            if col: c.set_cell_data_func(r, lambda cl, rd, m, it, hc=heatcol, cc=col: (rd.set_property("text", m[it][cc]), rd.set_property("cell-background-rgba", heat(m[it][hc]))))
            tv.append_column(c)
        tv.get_selection().connect("changed", self.on_sel)
        sw = Gtk.ScrolledWindow(); sw.add(tv); box.pack_start(sw, True, True, 0)
        self.note = Gtk.Label(label="", xalign=0); self.note.get_style_context().add_class("lmg-sub"); box.pack_start(self.note, False, False, 0)
        return box

    def on_search(self, e): self.query = e.get_text().strip().lower(); self.filt.refilter()
    def on_all(self, b): self.all_users = b.get_active(); self.sampler.all_users = self.all_users; self.rows.clear(); self.store.clear(); self.tick(True)
    def selected(self):
        m, it = self.tv.get_selection().get_selected()
        return m[it] if it else None

    def on_sel(self, sel):
        r = self.selected()
        self.end.set_sensitive(bool(r) and not r[8])
        self.note.set_text(L("This is a part of the system: it cannot be ended here.", "این بخشی از سیستم است و از اینجا بسته نمی‌شود.") if r and r[8] else "")

    def end_task(self, *_):
        r = self.selected()
        if not r or r[8]: return
        pids = list(r[7]); failed = 0
        for pid in pids:
            try: os.kill(pid, signal.SIGTERM)
            except PermissionError: failed += 1
            except ProcessLookupError: pass
        if failed: self.note.set_text(L("Not allowed: this program belongs to another user.", "اجازه نیست: این برنامه مال کاربر دیگری است."))
        def hard():
            for pid in pids:
                try:
                    if os.path.exists("/proc/%d" % pid): os.kill(pid, signal.SIGKILL)
                except Exception: pass
            return False
        GLib.timeout_add_seconds(3, hard)             # a program that ignores the polite request is ended for good after 3 s

    def update_processes(self):
        s = self.sampler; seen = set()
        for g in s.procs:
            name = g["name"]; seen.add(name)
            locked = any(T_is_protected(g, pid) for pid in g["pids"][:1])
            label = ("\U0001F512 " if locked else "") + name + ((" (%d)" % len(g["pids"])) if len(g["pids"]) > 1 else "")
            vals = [label, "%.1f%%" % g["cpu"], human(g["mem"]), T.rate_text(g["disk"]) if g["disk"] >= 1 else "0 MB/s",
                    g["cpu"], g["mem"], g["disk"], g["pids"], locked, min(100.0, g["cpu"] * 3), min(100.0, g["mem"] / max(1.0, s_total_mem()) * 100 * 4)]
            ref = self.rows.get(name)
            if ref and ref.valid():
                row = self.store[ref.get_path()]
                for i, v in enumerate(vals): row[i] = v
            else: self.rows[name] = Gtk.TreeRowReference.new(self.store, self.store.get_path(self.store.append(vals)))
        for name in list(self.rows):
            if name not in seen:
                ref = self.rows.pop(name)
                if ref.valid(): self.store.remove(self.store.get_iter(ref.get_path()))
        self.sumbar.set_text("CPU %.0f%%    %s %.0f%%    %s %s    %s %s" % (s.cpu, L("Memory", "حافظه"), s.mem, L("Disk", "دیسک"), T.rate_text(s.disk_r + s.disk_w),
                                                                         L("Network", "شبکه"), T.rate_text(s.net_s + s.net_r)))

    # ---------------- performance ----------------
    def build_performance(self):
        box = Gtk.Box(spacing=12); box.set_border_width(12)
        nav = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6); nav.set_size_request(190, -1)
        self.pstack = Gtk.Stack(); self.pnav = {}
        for key, en, fa in (("cpu", "CPU", "پردازنده"), ("mem", "Memory", "حافظه"), ("disk", "Disk", "دیسک"), ("net", "Network", "شبکه")):
            b = Gtk.Button(); b.get_style_context().add_class("lmg-nav"); b.set_relief(Gtk.ReliefStyle.NONE)
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); l1 = Gtk.Label(label=L(en, fa), xalign=0); l2 = Gtk.Label(label="", xalign=0); l2.get_style_context().add_class("lmg-sub")
            v.pack_start(l1, False, False, 0); v.pack_start(l2, False, False, 0); b.add(v); b.connect("clicked", lambda _b, k=key: self.pstack.set_visible_child_name(k))
            nav.pack_start(b, False, False, 0); self.pnav[key] = l2
            page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
            head = Gtk.Label(label=L(en, fa), xalign=0); head.get_style_context().add_class("lmg-title"); page.pack_start(head, False, False, 0)
            g = Graph(100 if key in ("cpu", "mem") else None)
            if key in ("disk", "net"): g.unit = lambda v: T.rate_text(v)
            page.pack_start(g, False, False, 0); self.pgraph[key] = g
            det = Gtk.Label(label="", xalign=0, wrap=True, selectable=False); det.get_style_context().add_class("lmg-sub"); page.pack_start(det, False, False, 0)
            self.pgraph[key + "_d"] = det
            if key == "disk":
                self.dbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8); page.pack_start(self.dbox, False, False, 0)
            sw = Gtk.ScrolledWindow(); sw.add(page); self.pstack.add_named(sw, key)
        box.pack_start(nav, False, False, 0); box.pack_start(self.pstack, True, True, 0)
        return box

    def update_performance(self):
        s = self.sampler; h = s.history; pg = self.pgraph
        pg["cpu"].set_data([(h["cpu"], BLUE)]); pg["mem"].set_data([(h["mem"], PINK)])
        pg["disk"].set_data([(h["disk_r"], CYAN), (h["disk_w"], GREEN)]); pg["net"].set_data([(h["net_r"], CYAN), (h["net_s"], GREEN)])
        ci = T.cpu_info(); mi = T.mem_info()
        self.pnav["cpu"].set_text("%.0f%%  %s" % (s.cpu, ("%.1f GHz" % (ci["mhz"] / 1000.0)) if ci["mhz"] else ""))
        self.pnav["mem"].set_text("%s / %s (%.0f%%)" % (human(mi["used"]), human(mi["total"]), s.mem))
        self.pnav["disk"].set_text("R %s  W %s" % (T.rate_text(s.disk_r), T.rate_text(s.disk_w)))
        self.pnav["net"].set_text("↓ %s  ↑ %s" % (T.rate_text(s.net_r), T.rate_text(s.net_s)))
        pg["cpu_d"].set_text("%s\n%s: %.0f%%    %s: %s    %s: %d    %s: %d\n%s: %d    %s: %s" % (ci["model"], L("Usage", "مصرف"), s.cpu, L("Speed", "سرعت"),
            ("%.2f GHz" % (ci["mhz"] / 1000.0)) if ci["mhz"] else "-", L("Cores", "هسته"), ci["cores"], L("Threads", "رشته"), ci["threads"],
            L("Processes", "پردازش‌ها"), ci["procs"], L("Up time", "زمان روشن بودن"), T.uptime_text(ci["uptime"])))
        pg["mem_d"].set_text("%s: %s    %s: %s    %s: %s\nSwap: %s / %s" % (L("In use", "در حال استفاده"), human(mi["used"]), L("Available", "در دسترس"), human(mi["available"]),
            L("Cached", "کش"), human(mi["cached"]), human(mi["swap_used"]), human(mi["swap_total"])))
        pg["disk_d"].set_text("%s: %s    %s: %s" % (L("Read", "خواندن"), T.rate_text(s.disk_r), L("Write", "نوشتن"), T.rate_text(s.disk_w)))
        pg["net_d"].set_text("%s: %s    %s: %s" % (L("Receive", "دریافت"), T.rate_text(s.net_r), L("Send", "ارسال"), T.rate_text(s.net_s)))
        if self.pstack.get_visible_child_name() == "disk" and int(GLib.get_monotonic_time() / 1e6) % 5 == 0: self.fill_disks()

    def fill_disks(self):
        for c in self.dbox.get_children(): self.dbox.remove(c)
        for d in T.disks():
            row = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
            row.pack_start(Gtk.Label(label="%s   %s   (%s)" % (d["mount"], d["dev"], d["fs"]), xalign=0), False, False, 0)
            pb = Gtk.ProgressBar(fraction=d["percent"] / 100.0, show_text=True, text="%s / %s  (%.0f%%)" % (human(d["used"]), human(d["total"]), d["percent"])); row.pack_start(pb, False, False, 0)
            self.dbox.pack_start(row, False, False, 0)
        self.dbox.show_all()

    # ---------------- startup ----------------
    def build_startup(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8); box.set_border_width(12)
        n = Gtk.Label(label=L("Programs that start when you sign in. Turn one off to make sign-in faster. System items are locked.",
                              "برنامه‌هایی که با ورود شما شروع می‌شوند. برای سریع‌تر شدن ورود، موردی را خاموش کنید. موارد سیستمی قفل هستند."), xalign=0, wrap=True)
        n.get_style_context().add_class("lmg-sub"); box.pack_start(n, False, False, 0)
        self.sstore = Gtk.ListStore(str, str, str, bool, bool)          # file, name, exec, enabled, locked
        tv = Gtk.TreeView(model=self.sstore)
        tg = Gtk.CellRendererToggle(); tg.connect("toggled", self.on_startup_toggle)
        c = Gtk.TreeViewColumn(L("On", "روشن"), tg, active=3, activatable=-1, sensitive=-1); c.set_cell_data_func(tg, lambda cl, r, m, it, d=None: (r.set_property("active", m[it][3]), r.set_property("activatable", not m[it][4]), r.set_property("sensitive", not m[it][4])))
        tv.append_column(c)
        r = Gtk.CellRendererText(); c = Gtk.TreeViewColumn(L("Name", "نام"), r, text=1); c.set_expand(True); c.set_resizable(True); tv.append_column(c)
        r = Gtk.CellRendererText(); r.set_property("ellipsize", 3); c = Gtk.TreeViewColumn(L("Command", "فرمان"), r, text=2); c.set_expand(True); tv.append_column(c)
        sw = Gtk.ScrolledWindow(); sw.add(tv); box.pack_start(sw, True, True, 0)
        self.fill_startup(); return box

    def fill_startup(self):
        self.sstore.clear()
        lang = "fa" if L("en", "fa") != "en" else "en"
        for e in T.autostart_entries(lang): self.sstore.append([e["file"], e["name"], e["exec"], e["enabled"], is_protected_autostart(e["file"])])

    def on_startup_toggle(self, cell, path):
        row = self.sstore[path]
        if row[4]: return
        row[3] = not row[3]; T.set_autostart(row[0], row[3])

    # ---------------- timer ----------------
    def tick(self, force=False):
        page = self.nb.get_current_page()
        try:
            self.sampler.sample(procs=(page == 0))
            if page == 0: self.update_processes()
            elif page == 1: self.update_performance()
        except Exception as e: print("taskmgr:", e)
        return True if not force else False

def T_is_protected(g, pid): return is_protected_proc(g["name"], g.get("cmd", ""), pid)
_total = [0]
def s_total_mem():
    if not _total[0]:
        import psutil; _total[0] = psutil.virtual_memory().total
    return _total[0]

def main():
    s = load_settings(); init_i18n(s); load_css()
    Win(); Gtk.main()

if __name__ == "__main__":
    main()
