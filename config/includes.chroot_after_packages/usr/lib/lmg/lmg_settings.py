#!/usr/bin/python3
"""LMG Settings: its own app (moved out of the Control Panel). Category list on the left, one section per page."""
import importlib, os, sys
_D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, _D); sys.path.insert(0, _D + "/modules"); sys.path.insert(0, "/usr/lib/lmg"); sys.path.insert(0, "/usr/lib/lmg/modules")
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

# key -> (group, badge colour)
STYLE = {"about": ("sys", "blue"), "display": ("sys", "blue"), "power": ("sys", "blue"), "startup": ("sys", "blue"),
         "appearance": ("pers", "purple"), "taskbar": ("pers", "purple"), "desktop": ("pers", "purple"), "windows": ("pers", "purple"), "sidebar": ("pers", "purple"), "livewall": ("pers", "purple"),
         "touchpad": ("dev", "teal"), "keyboard": ("dev", "teal"), "screenshot": ("dev", "teal"), "record": ("dev", "teal"), "facelock": ("dev", "teal"),
         "tools": ("tools", "amber")}
SUBS = {"about": L("Your computer and LMG OS at a glance.", "رایانه و LMG OS در یک نگاه."), "display": L("Resolution, scale, fonts and cursor size.", "وضوح، مقیاس، فونت و اندازهٔ نشانگر."),
        "power": L("Sleep, screen off and what the buttons do.", "خواب، خاموش شدن صفحه و کار دکمه‌ها."), "startup": L("What starts with the computer and how fast it boots.", "آنچه با روشن شدن رایانه شروع می‌شود و سرعت بوت."),
        "appearance": L("Wallpaper, language, sounds and animations.", "والپیپر، زبان، صداها و انیمیشن‌ها."), "taskbar": L("Position, size, clock and pinned apps.", "جای نوار، اندازه، ساعت و برنامه‌های سنجاق‌شده."),
        "desktop": L("Icons, folders and how the desktop is laid out.", "آیکن‌ها، پوشه‌ها و چیدمان دسکتاپ."), "windows": L("Snapping, buttons, focus and workspaces.", "چسباندن پنجره، دکمه‌ها، فوکوس و دسکتاپ‌ها."),
        "sidebar": L("The side panel and its widgets.", "پنل کناری و ویجت‌هایش."), "livewall": L("Use a video as your desktop background.", "یک ویدیو را پس‌زمینهٔ دسکتاپ کنید."),
        "touchpad": L("Tap, scroll, pointer speed and three-finger gestures.", "ضربه، اسکرول، سرعت اشاره‌گر و ژست‌های سه‌انگشتی."), "keyboard": L("Layouts and the language switch.", "چیدمان کیبورد و تغییر زبان."),
        "screenshot": L("Where screenshots go and which keys take them.", "مسیر ذخیرهٔ اسکرین‌شات و کلیدهای میانبر."), "record": L("Record the screen with sound; hotkey Win+Shift+R.", "ضبط صفحه با صدا؛ میانبر Win+Shift+R."),
        "facelock": L("Unlock the computer with your face.", "باز کردن قفل رایانه با چهره."), "tools": L("Sound, network, display and default apps.", "صدا، شبکه، نمایش و برنامه‌های پیش‌فرض.")}
GROUPS = [("sys", L("System", "سیستم")), ("pers", L("Personalisation", "شخصی‌سازی")), ("dev", L("Devices and input", "دستگاه‌ها و ورودی")), ("tools", L("Tools", "ابزارها"))]

class Win(Gtk.Window):
    def __init__(self, start="appearance"):
        super().__init__(title=t("settings")); self.set_default_size(1020, 700); self.set_icon_name("lmg-settings")
        import lmgui
        paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL); self.add(paned)
        self.nav = lmgui.NavList(self.show)
        side, self.search = lmgui.sidebar(t("settings"), "LMG OS " + VERSION, self.nav, self.on_search, footer="Build " + BUILD + "  \u00b7  Minesword Team")
        self.search.set_placeholder_text(L("Find a setting", "جستجوی تنظیمات"))
        self.stack = lmgui.content_area(Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=150)); self.stack.set_hhomogeneous(False)
        self.btns = self.nav.items
        mod = importlib.import_module("settings"); more = importlib.import_module("settings_more")
        for g, gname in GROUPS:
            self.nav.group(gname)
            for key, icon, label, words in CATS:
                if STYLE.get(key, ("sys",))[0] != g: continue
                col = STYLE[key][1]; self.nav.item(key, icon, t(label), col, words)
                page = (more.Page(self, section=key) if key in MORE else mod.Page(self, section=key))
                lmgui.decorate(page.box, lmgui.gl(key, icon), col, t(label), SUBS.get(key)); page.show_all(); self.stack.add_named(page, key)
        paned.pack1(side, False, False); paned.pack2(self.stack, True, False); paned.set_position(250)
        scrollable_window(self); self.show_all(); self.show(start if start in self.btns else "about")
        self.cam_watch()
        GLib.timeout_add_seconds(3, lambda: (self.cam_watch(), True)[1])

    def cam_watch(self):
        """Face Lock appears in the list only while the computer has a camera (also when one is plugged in while it runs)."""
        try:
            import face_lock; has = bool(face_lock.cameras())
        except Exception: has = False
        if has != getattr(self, "_cam", None):
            self._cam = has; self.nav.set_hidden("facelock", not has)
            if not has and self.stack.get_visible_child_name() == "facelock": self.show("about")

    def on_search(self, e):
        first = self.nav.filter(e.get_text())
        if e.get_text().strip() and first: self.show(first)

    def show(self, k):
        self.stack.set_visible_child_name(k); self.nav.active(k)

def main():
    s = load_settings(); init_i18n(s); load_css()
    w = Win(sys.argv[1] if len(sys.argv) > 1 else "appearance"); w.connect("destroy", Gtk.main_quit); Gtk.main()

if __name__ == "__main__":
    main()
