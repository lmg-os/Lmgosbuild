#!/usr/bin/python3
"""LMG OS Control Panel: 15% module list on the left, 85% content on the right."""
import importlib, os, sys
_D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, _D); sys.path.insert(0, _D + "/modules"); sys.path.insert(0, "/usr/lib/lmg"); sys.path.insert(0, "/usr/lib/lmg/modules")
from lmgcommon import *
from gi.repository import GdkPixbuf
from settings_more import L

MODULES = ["welcome", "update", "upgrade", "backup", "repair", "ram", "hardware", "drivers", "accounts", "test", "disk"]
ICONS = {"welcome": "user-home-symbolic", "update": "software-update-available-symbolic", "upgrade": "go-up-symbolic", "ram": "computer-symbolic", "taskmgr": "utilities-system-monitor-symbolic",
         "hardware": "drive-harddisk-symbolic", "drivers": "application-x-firmware-symbolic", "accounts": "system-users-symbolic", "test": "emblem-ok-symbolic", "disk": "drive-multidisk-symbolic",
         "gaming": "input-gaming-symbolic", "backup": "document-save-symbolic", "repair": "emblem-system-symbolic"}

COLORS_ = {"welcome": "blue", "update": "blue", "upgrade": "blue", "backup": "teal", "repair": "teal", "ram": "teal", "disk": "teal",
           "hardware": "amber", "drivers": "amber", "test": "amber", "accounts": "purple"}
SUBS_ = {"welcome": L("Status of your system and quick actions.", "وضعیت سیستم و اقدام‌های سریع."), "update": L("Keep LMG OS and its apps up to date.", "LMG OS و برنامه‌هایش را به‌روز نگه دارید."),
         "upgrade": L("Move to a newer LMG OS release.", "رفتن به نسخهٔ جدیدتر LMG OS."), "backup": L("Back up your files and restore them.", "پشتیبان‌گیری و بازیابی فایل‌ها."),
         "repair": L("Fix boot, packages and common problems.", "تعمیر بوت، بسته‌ها و مشکلات رایج."), "ram": L("Memory use and cleaning.", "مصرف حافظه و پاک‌سازی."),
         "disk": L("Disks, partitions and free space.", "دیسک‌ها، پارتیشن‌ها و فضای آزاد."), "hardware": L("What is inside this computer.", "داخل این رایانه چیست."),
         "drivers": L("Graphics, Wi-Fi and other drivers.", "درایور کارت گرافیک، وای‌فای و ..."), "test": L("A quick health test of the system.", "تست سریع سلامت سیستم."),
         "accounts": L("Users, passwords and permissions.", "کاربران، رمزها و دسترسی‌ها.")}

class Win(Gtk.Window):
    def _fit_size(self):
        # never bigger than the screen minus the taskbar and some desktop showing around it
        try:
            d = Gdk.Display.get_default(); m = d.get_primary_monitor() or d.get_monitor(0); g = m.get_workarea()
            w, h = min(1120, int(g.width * 0.84)), min(700, int(g.height * 0.86))
        except Exception:
            w, h = 1000, 640
        self.set_default_size(w, h)

    def __init__(self, start="welcome"):
        super().__init__(title=t("app_title"))
        self._fit_size();  self.set_icon_name("lmg-control-panel")
        self.pages, self.btns, self.cur = {}, {}, None
        paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL); self.add(paned); self.paned = paned
        import lmgui
        self.nav = lmgui.NavList(self.show_page); self.btns = self.nav.items
        for gname, mods in ((L("Overview", "نمای کلی"), ("welcome", "update", "upgrade")), (L("Care", "نگهداری"), ("backup", "repair", "ram", "disk")),
                            (L("Hardware", "سخت‌افزار"), ("hardware", "drivers", "test")), (L("People", "کاربران"), ("accounts",))):
            self.nav.group(gname)
            for m in mods: self.nav.item(m, ICONS[m], t(m), COLORS_[m])
        side, _s = lmgui.sidebar("LMG OS", L("Control Panel", "کنترل پنل"), self.nav, None, footer=f"{t('version')} {VERSION}  \u00b7  Build {BUILD}\n{t('team')}")
        self.stack = lmgui.content_area(Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=240)); self.stack.set_hhomogeneous(False)
        paned.pack1(side, False, False); paned.pack2(self.stack, True, False)
        self.connect("size-allocate", self.on_size)
        scrollable_window(self); self.show_all(); self.show_page(start)
        self._fade()

    def _fade(self):
        if load_settings().get("light_mode"): return
        self.set_opacity(0.0); self._t0 = GLib.get_monotonic_time()
        def step():
            p = min(1.0, (GLib.get_monotonic_time() - self._t0) / 260000.0); self.set_opacity(p)
            return p < 1.0
        GLib.timeout_add(16, step)

    def on_size(self, w, alloc):
        pos = max(236, int(alloc.width * 0.21))
        if abs(self.paned.get_position() - pos) > 2: self.paned.set_position(pos)

    def show_page(self, m):
        if m not in MODULES: m = "welcome"
        if self.cur and self.cur in self.pages: self.pages[self.cur].on_hide()
        if m not in self.pages:
            try:
                page = importlib.import_module(m).Page(self)
            except Exception as e:
                page = PageBase(self); page.box.pack_start(Gtk.Label(label=f"{m}: {e}"), False, False, 0)
            import lmgui
            if m != 'welcome': lmgui.decorate(page.box, lmgui.gl(m, ICONS[m]), COLORS_[m], t(m), SUBS_.get(m))     # the first page has its own header
            page.show_all(); self.pages[m] = page; self.stack.add_named(page, m)
        self.stack.set_visible_child_name(m); self.pages[m].on_show(); self.cur = m
        self.nav.active(m)

def main():
    s = load_settings(); init_i18n(s); load_css(); block_if_restricted("Control Panel")
    start = sys.argv[1] if len(sys.argv) > 1 else "welcome"
    if start == "taskmgr":                          # the Task Manager is its own app now (old shortcuts still work)
        os.execvp("lmg-taskmgr", ["lmg-taskmgr"])
    if start == "settings": os.execv("/usr/local/bin/lmg-settings", ["lmg-settings"])
    w = Win(start); w.connect("destroy", Gtk.main_quit); Gtk.main()

if __name__ == "__main__":
    main()
