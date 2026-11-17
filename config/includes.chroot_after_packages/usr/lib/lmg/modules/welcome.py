import os
from lmgcommon import *
from settings_more import L

class Page(PageBase):
    def __init__(self, win=None):
        super().__init__(win)
        top = Gtk.Box(spacing=20); top.get_style_context().add_class("lmg-hero")
        try:
            from gi.repository import GdkPixbuf
            pb = GdkPixbuf.Pixbuf.new_from_file_at_size(SHARE + "/branding/logo-main.png", 96, 96)
            self.logo = Gtk.Image.new_from_pixbuf(pb); top.pack_start(self.logo, False, False, 0)
        except Exception:
            pass
        top.pack_start(heading(t("welcome_title"), t("welcome_sub")), True, True, 0)
        self.box.pack_start(top, False, False, 0)

        if is_live():
            note = Gtk.Label(label=t("live_note"), xalign=0, wrap=True); note.get_style_context().add_class("lmg-warn")
            self.box.pack_start(note, False, False, 0)
            b = Gtk.Button(label=t("install_btn")); b.get_style_context().add_class("suggested-action")
            b.connect("clicked", lambda *_: spawn(["lmg-install"])); b.set_halign(Gtk.Align.START)
            self.box.pack_start(b, False, False, 0)

        self.upd_box = Gtk.Box(spacing=12); self.upd_box.get_style_context().add_class("lmg-card")
        self.upd_lbl = Gtk.Label(label="", xalign=0, wrap=True); self.upd_lbl.get_style_context().add_class("lmg-title")
        ub = Gtk.Button(label=t("upd_open")); ub.get_style_context().add_class("suggested-action")
        ub.connect("clicked", lambda *_: win and win.show_page("update"))
        self.upd_box.pack_start(self.upd_lbl, True, True, 0); self.upd_box.pack_start(ub, False, False, 0)
        self.upd_box.set_no_show_all(True)
        self.box.pack_start(self.upd_box, False, False, 0)
        # drivers and gaming tools: shown until the person has searched and installed what fits this computer
        self.drv_box = Gtk.Box(spacing=12); self.drv_box.get_style_context().add_class("lmg-card")
        dt = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        a1 = Gtk.Label(label=L("Drivers and Windows Gaming", "درایورها و Windows Gaming"), xalign=0); a1.get_style_context().add_class("lmg-title")
        a2 = Gtk.Label(label=L("Find the drivers and gaming tools that fit this computer. Nothing is installed without asking.",
                               "درایورها و ابزارهای بازیِ مناسب این رایانه را پیدا کنید. بدون پرسیدن چیزی نصب نمی‌شود."), xalign=0, wrap=True); a2.get_style_context().add_class("lmg-sub")
        dt.pack_start(a1, False, False, 0); dt.pack_start(a2, False, False, 0)
        db = Gtk.Button(label=L("Open LMG Check", "باز کردن LMG Check")); db.get_style_context().add_class("suggested-action")
        db.connect("clicked", lambda *_: win and win.show_page("test"))
        self.drv_box.pack_start(dt, True, True, 0); self.drv_box.pack_start(db, False, False, 0)
        self.drv_box.set_no_show_all(True)
        self.box.pack_start(self.drv_box, False, False, 0)
        self.revealers = []
        # live status strip
        self.stats = {}
        sr = Gtk.Box(spacing=12, homogeneous=True)
        for key, lab in (("ram", L("Memory in use", "حافظه در حال استفاده")), ("disk", L("Free space", "فضای آزاد")), ("up", L("Running for", "مدت روشن بودن")), ("upd", L("Updates", "به‌روزرسانی‌ها"))):
            bx = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2); bx.get_style_context().add_class("lmg-card")
            v = Gtk.Label(label="…", xalign=0); v.get_style_context().add_class("lmg-stat")
            l = Gtk.Label(label=lab, xalign=0); l.get_style_context().add_class("lmg-sub")
            bx.pack_start(v, False, False, 0); bx.pack_start(l, False, False, 0); self.stats[key] = v; sr.pack_start(bx, True, True, 0)
        self.box.pack_start(sr, False, False, 0)
        # quick actions
        q = Gtk.Label(label=L("Quick actions", "دسترسی سریع"), xalign=0); q.get_style_context().add_class("lmg-title"); self.box.pack_start(q, False, False, 0)
        grid = Gtk.Grid(column_spacing=12, row_spacing=12, column_homogeneous=True)
        acts = [("lmg-settings", L("Settings", "تنظیمات"), L("Taskbar, desktop, windows, power", "نوار وظیفه، دسکتاپ، پنجره‌ها، برق"), lambda: spawn(["lmg-settings"])),
                ("lmg-store", L("LMG Store", "فروشگاه LMG"), L("Apps, games and tools", "برنامه‌ها، بازی‌ها و ابزارها"), lambda: spawn(["lmg-store"])),
                ("lmg-control-panel", L("Update", "به‌روزرسانی"), L("Check and install updates safely", "جستجو و نصب امن به‌روزرسانی"), lambda: win and win.show_page("update")),
                ("lmg-taskmgr", L("Task manager", "مدیر وظایف"), L("See what uses memory and CPU", "ببین چه چیزی رم و پردازنده می‌خورد"), lambda: win and win.show_page("taskmgr")),
                ("lmg-tutorial", L("Tutorial", "آموزش"), L("A 2-minute tour of LMG OS", "تور ۲ دقیقه‌ای LMG OS"), lambda: spawn(["lmg-tutorial"])),
                ("lmg-packages", L("Packages", "بسته‌ها"), L("Install and remove programs", "نصب و حذف برنامه‌ها"), lambda: spawn(["lmg-packages"]))]
        for i, (ic, ti, su, fn) in enumerate(acts):
            btn = Gtk.Button(); btn.get_style_context().add_class("lmg-tile"); btn.connect("clicked", lambda *_, f=fn: f())
            h = Gtk.Box(spacing=14); h.pack_start(Gtk.Image.new_from_icon_name(ic, Gtk.IconSize.DIALOG), False, False, 0)
            tx = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, valign=Gtk.Align.CENTER)
            a1 = Gtk.Label(label=ti, xalign=0); a1.get_style_context().add_class("lmg-title"); a2 = Gtk.Label(label=su, xalign=0, wrap=True, max_width_chars=26); a2.get_style_context().add_class("lmg-sub")
            tx.pack_start(a1, False, False, 0); tx.pack_start(a2, False, False, 0); h.pack_start(tx, True, True, 0); btn.add(h)
            rv = Gtk.Revealer(transition_type=Gtk.RevealerTransitionType.SLIDE_UP, transition_duration=320, reveal_child=False); rv.add(btn); self.revealers.append(rv)
            grid.attach(rv, i % 3, i // 3, 1, 1)
        self.box.pack_start(grid, False, False, 0)
        # what LMG OS is about, in one line each
        f = Gtk.Label(label="  ·  ".join(t(k) for k in ("feat_light", "feat_secure", "feat_apps", "feat_neon", "feat_tools")), xalign=0, wrap=True); f.get_style_context().add_class("lmg-sub")
        self.box.pack_start(f, False, False, 0)
        tm = Gtk.Label(label=f"{TEAM}  ·  LMG OS {VERSION}", xalign=0); tm.get_style_context().add_class("lmg-team")
        self.box.pack_start(tm, False, False, 0)

    def _update_banner(self):
        try:
            import json
            i = json.load(open("/var/lib/lmg/update-info.json"))
        except Exception:
            i = {}
        n = int(i.get("count") or 0)
        if n and not is_live():
            size = human(i.get("remaining") or i.get("total") or 0)
            key = "upd_banner_ready" if i.get("downloaded") else "upd_banner_new"
            self.upd_lbl.set_text(f"{t(key)}  ·  {n} {t('upd_count')}  ·  {size}")
            self.upd_box.show_all()
        else:
            self.upd_box.hide()

    def _stats(self):
        try:
            mi = {k: int(v.split()[0]) for k, v in (ln.split(":", 1) for ln in open("/proc/meminfo"))}
            used = (mi["MemTotal"] - mi["MemAvailable"]) / 1048576.0; tot = mi["MemTotal"] / 1048576.0
            self.stats["ram"].set_text("%.1f / %.1f GB" % (used, tot))
            import shutil, json
            self.stats["disk"].set_text("%.0f GB" % (shutil.disk_usage("/").free / 1e9))
            up = int(float(open("/proc/uptime").read().split()[0])); h, m = divmod(up // 60, 60)
            self.stats["up"].set_text(("%d h %d min" % (h, m)) if h else ("%d min" % m))
            try: n = int((json.load(open("/var/lib/lmg/update-info.json")).get("count")) or 0)
            except Exception: n = 0
            self.stats["upd"].set_text(L("Up to date", "به‌روز") if not n else L("%d available" % n, "%d مورد جدید" % n))
        except Exception: pass
        return True

    def _drv_banner(self):
        if is_live(): self.drv_box.hide(); return
        def work():
            import driverui
            if not os.path.exists(driverui.INFO): return True           # never searched: offer it
            return bool(driverui.pending_items())
        def done(show):
            if isinstance(show, Exception): return
            (self.drv_box.show_all if show else self.drv_box.hide)()
        in_thread(work, done)

    def on_show(self):
        self._update_banner(); self._stats(); self._drv_banner()
        if not getattr(self, "_st", 0): self._st = GLib.timeout_add_seconds(4, self._stats)
        for i, rv in enumerate(getattr(self, "revealers", [])):
            rv.set_reveal_child(False)
            GLib.timeout_add(120 + i * 110, lambda r=rv: (r.set_reveal_child(True), False)[1])
        if load_settings().get("light_mode") or not hasattr(self, "logo"): return
        import math
        self._ph = 0.0
        def pulse():
            self._ph += 0.12; self.logo.set_opacity(0.78 + 0.22 * math.sin(self._ph)); return True
        if getattr(self, "_src", 0): GLib.source_remove(self._src)
        self._src = GLib.timeout_add(80, pulse)

    def on_hide(self):
        if getattr(self, "_st", 0): GLib.source_remove(self._st); self._st = 0
        if getattr(self, "_src", 0): GLib.source_remove(self._src); self._src = 0
