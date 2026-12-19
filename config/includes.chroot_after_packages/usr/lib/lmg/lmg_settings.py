#!/usr/bin/python3
"""LMG Settings: its own app (moved out of the Control Panel). Category list on the left, one section per page."""
import importlib, sys
sys.path.insert(0, "/usr/lib/lmg"); sys.path.insert(0, "/usr/lib/lmg/modules")
from lmgcommon import *

from settings_more import L
MORE = ("livewall", "touchpad", "record", "facelock", "about", "display", "taskbar", "desktop", "windows", "power", "screenshot")
# key, icon, label, search words
CATS = [("about", "computer-symbolic", L("System", "سیستم"), "about system version device name memory cpu"),
        ("display", "video-display-symbolic", L("Display", "نمایشگر"), "display screen resolution scale dpi font cursor size"),
        ("appearance", "applications-graphics-symbolic", t("appearance"), "appearance wallpaper language sound usb light mode animations theme"),
        ("taskbar", "view-continuous-symbolic", L("Taskbar", "نوار وظیفه"), "taskbar panel hide auto position clock time height icons"),
        ("desktop", "user-desktop-symbolic", L("Desktop", "دسکتاپ"), "desktop icons folders layout wallpaper fit tooltip trash home"),
        ("windows", "window-new-symbolic", L("Windows", "پنجره‌ها"), "windows snap tile buttons title focus workspaces"),
        ("sidebar", "view-sidebar-symbolic", t("sidebar"), "sidebar dock pin"),
        ("power", "battery-symbolic", L("Power and sleep", "برق و خواب"), "power sleep battery lid screen off button"),
        ("screenshot", "applets-screenshooter-symbolic", L("Screenshot", "اسکرین‌شات"), "screenshot print screen prtsc capture picture folder"),
        ("livewall", "video-x-generic-symbolic", L("Live wallpaper", "والپیپر زنده"), "wallpaper video animated live background mpv"),
        ("touchpad", "input-touchpad-symbolic", L("Touchpad", "تاچ‌پد"), "touchpad gestures tap click scroll natural pointer speed swipe fingers mouse"),
        ("record", "media-record-symbolic", L("Screen recording", "ضبط صفحه"), "screen record recorder video capture screencast hotkey"),
        ("facelock", "camera-web-symbolic", L("Face Lock", "قفل چهره"), "face lock camera unlock face recognition login lock screen webcam"),
        ("startup", "system-run-symbolic", t("set_startup"), "startup fast boot login automatic sign in"),
        ("keyboard", "input-keyboard-symbolic", t("keyboard"), "keyboard layout language persian"),
        ("tools", "preferences-system-symbolic", t("system_tools"), "tools sound network display default apps bottles")]

class Win(Gtk.Window):
    def __init__(self, start="appearance"):
        super().__init__(title=t("settings")); self.set_default_size(980, 680); self.set_icon_name("lmg-settings")
        paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL); self.add(paned)
        side = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); side.get_style_context().add_class("lmg-side")
        title = Gtk.Label(label=t("settings")); title.get_style_context().add_class("lmg-title"); title.set_margin_top(16); title.set_margin_bottom(10)
        side.pack_start(title, False, False, 0)
        self.search = Gtk.SearchEntry(placeholder_text=L("Find a setting", "جستجوی تنظیمات")); self.search.set_margin_start(10); self.search.set_margin_end(10); self.search.set_margin_bottom(8)
        self.search.connect("search-changed", self.on_search); side.pack_start(self.search, False, False, 0)
        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=150); self.stack.set_hhomogeneous(False)
        self.btns = {}
        mod = importlib.import_module("settings"); more = importlib.import_module("settings_more"); self.words = {}
        for key, icon, label, words in CATS:
            self.words[key] = (label + " " + words).lower()
            b = Gtk.Button(); b.get_style_context().add_class("lmg-nav"); b.set_relief(Gtk.ReliefStyle.NONE)
            h = Gtk.Box(spacing=8); h.pack_start(Gtk.Image.new_from_icon_name(icon, Gtk.IconSize.BUTTON), False, False, 0)
            h.pack_start(Gtk.Label(label=t(label), xalign=0), True, True, 0); b.add(h)
            b.connect("clicked", lambda _b, k=key: self.show(k)); side.pack_start(b, False, False, 0); self.btns[key] = b
            page = (more.Page(self, section=key) if key in MORE else mod.Page(self, section=key)); page.show_all(); self.stack.add_named(page, key)
        paned.pack1(side, False, False); paned.pack2(self.stack, True, False); paned.set_position(210)
        scrollable_window(self); self.show_all(); self.show(start if start in self.btns else "about")
        self.cam_watch()
        GLib.timeout_add_seconds(3, lambda: (self.cam_watch(), True)[1])

    def cam_watch(self):
        """Face Lock appears in the list only while the computer has a camera (also when one is plugged in while it runs)."""
        try:
            import face_lock; has = bool(face_lock.cameras())
        except Exception: has = False
        b = self.btns["facelock"]
        if has != getattr(self, "_cam", None):
            self._cam = has; b.set_visible(has and self._matches("facelock"))
            if not has and self.stack.get_visible_child_name() == "facelock": self.show("about")

    def _matches(self, k):
        q = self.search.get_text().strip().lower()
        return (not q) or all(w in self.words[k] for w in q.split())

    def on_search(self, e):
        q = e.get_text().strip().lower(); first = None
        for k, b in self.btns.items():
            hit = ((not q) or all(w in self.words[k] for w in q.split())) and (k != "facelock" or getattr(self, "_cam", False)); b.set_visible(hit)
            if hit and first is None: first = k
        if q and first: self.show(first)

    def show(self, k):
        self.stack.set_visible_child_name(k)
        for n, b in self.btns.items():
            (b.get_style_context().add_class if n == k else b.get_style_context().remove_class)("active")

def main():
    s = load_settings(); init_i18n(s); load_css()
    w = Win(sys.argv[1] if len(sys.argv) > 1 else "appearance"); w.connect("destroy", Gtk.main_quit); Gtk.main()

if __name__ == "__main__":
    main()
