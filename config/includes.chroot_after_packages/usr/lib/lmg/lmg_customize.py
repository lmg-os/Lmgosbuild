#!/usr/bin/python3
"""LMG Customize: change how the whole desktop looks. Colours, windows, panel, start menu, tiling, mouse, boot and shutdown screens.
The name "LMG OS" is part of the system and cannot be changed here (GRUB entry, boot screen, About)."""
import os, subprocess, sys
sys.path.insert(0, "/usr/lib/lmg"); sys.path.insert(0, "/usr/lib/lmg/modules")
from lmgcommon import *
from settings_more import L, row, sw_row, combo_row, scale_row, group, note
import look_engine as E

SWATCH = {"blue": "#2d8cff", "green": "#22d36b", "red": "#ff4d5e", "purple": "#a05bff", "orange": "#ff8a2b", "pink": "#ff4fa3", "teal": "#19c9b8"}
NAMES = {"blue": ("Blue", "آبی"), "green": ("Green", "سبز"), "red": ("Red", "قرمز"), "purple": ("Purple", "بنفش"), "orange": ("Orange", "نارنجی"),
         "pink": ("Pink", "صورتی"), "teal": ("Teal", "فیروزه‌ای")}

def cursor_themes():
    found = set()
    for base in ("/usr/share/icons", os.path.expanduser("~/.icons"), os.path.expanduser("~/.local/share/icons")):
        try:
            for n in os.listdir(base):
                if os.path.isdir(os.path.join(base, n, "cursors")): found.add(n)
        except Exception: pass
    return sorted(found) or ["LMG-Cursor"]

class Win(Gtk.Window):
    def __init__(self):
        super().__init__(title="LMG Customize"); self.set_default_size(980, 700); self.set_icon_name("lmg-customize")
        self.look = E.load_current(); self.saved = dict(self.look); self.boot0, self.grub0 = self.look["boot"], self.look["grub"]
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        for m in ("start", "end", "top", "bottom"): getattr(root, "set_margin_" + m)(14)
        self.add(root)
        root.pack_start(heading("LMG Customize", L("Make the desktop yours - colours, windows, panel, tiling, mouse, boot and shutdown screens.",
                                                  "دسکتاپ را مال خودت کن - رنگ، پنجره، پنل، تایلینگ، موس و صفحهٔ روشن و خاموش شدن.")), False, False, 0)
        body = Gtk.Box(spacing=12); root.pack_start(body, True, True, 0)
        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        side = Gtk.StackSidebar(); side.set_stack(self.stack); side.set_size_request(190, -1); body.pack_start(side, False, False, 0)
        body.pack_start(self.stack, True, True, 0)
        for key, title_, fn in (("presets", L("Looks", "ظاهرهای آماده"), self.pg_presets), ("colors", L("Colours", "رنگ‌ها"), self.pg_colors),
                                ("windows", L("Windows", "پنجره‌ها"), self.pg_windows), ("panel", L("Panel & Start menu", "پنل و منوی استارت"), self.pg_panel),
                                ("tiling", L("Tiling", "تایلینگ"), self.pg_tiling), ("mouse", L("Mouse", "موس"), self.pg_mouse),
                                ("boot", L("Boot & shutdown", "بوت و خاموشی"), self.pg_boot)):
            sw = Gtk.ScrolledWindow(); inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
            for m in ("start", "end", "top", "bottom"): getattr(inner, "set_margin_" + m)(6)
            sw.add(inner); fn(inner); self.stack.add_titled(sw, key, title_)
        bar = Gtk.Box(spacing=8)
        self.status = Gtk.Label(label="", xalign=0); self.status.get_style_context().add_class("lmg-sub"); bar.pack_start(self.status, True, True, 0)
        lock = Gtk.Label(label="🔒 " + L('The name "LMG OS" is part of the system and stays.', 'نام «LMG OS» بخشی از سیستم است و ثابت می‌ماند.')); lock.get_style_context().add_class("lmg-sub")
        bar.pack_start(lock, False, False, 8)
        self.btn_rev = Gtk.Button(label=L("Revert", "برگرداندن")); self.btn_rev.connect("clicked", self.revert)
        self.btn_apply = Gtk.Button(label=L("Apply", "اعمال")); self.btn_apply.get_style_context().add_class("suggested-action"); self.btn_apply.connect("clicked", self.apply)
        bar.pack_end(self.btn_apply, False, False, 0); bar.pack_end(self.btn_rev, False, False, 0)
        root.pack_start(bar, False, False, 0)
        self.show_all(); self.mark()

    # -- state --
    def set(self, k, v):
        self.look[k] = v; self.look = E.normalize(self.look); self.mark()

    def mark(self):
        dirty = self.look != self.saved
        self.btn_apply.set_sensitive(dirty); self.btn_rev.set_sensitive(dirty)
        self.status.set_text(L("Changes are not applied yet.", "تغییرات هنوز اعمال نشده.") if dirty else "")

    def revert(self, *_):
        self.look = dict(self.saved); self.mark()
        self.status.set_text(L("Reverted. Reopen the page to see the old values.", "برگردانده شد. برای دیدن مقدارها صفحه را دوباره باز کن."))

    def apply(self, *_):
        self.btn_apply.set_sensitive(False); self.status.set_text(L("Applying...", "در حال اعمال..."))
        look = dict(self.look)
        def work():
            res = E.apply(look)
            rc = 0
            if look["boot"] != self.boot0: rc |= subprocess.run(admin_cmd("boot-style", look["boot"]), capture_output=True).returncode
            if look["grub"] != self.grub0: rc |= subprocess.run(admin_cmd("grub-style", look["grub"]), capture_output=True).returncode
            return res, rc
        def done(r):
            if isinstance(r, Exception): self.status.set_text(str(r)); self.mark(); return
            res, rc = r; self.saved = dict(res); self.boot0, self.grub0 = res["boot"], res["grub"]; self.look = dict(res)
            load_css(); self.mark()
            self.status.set_text(L("Done.", "انجام شد.") + ("" if rc == 0 else " " + L("(boot / GRUB colours were not changed)", "(رنگ بوت و GRUB تغییر نکرد)")))
        in_thread(work, done)

    # -- pages --
    def pg_presets(self, box):
        box.pack_start(note(L("One click gives the whole desktop a new look. Pick one, then fine-tune it in the other pages.",
                              "با یک کلیک ظاهر کل دسکتاپ عوض می‌شود. یکی را انتخاب کن و بعد در صفحه‌های دیگر ریزتنظیمش کن.")), False, False, 0)
        for k, p in E.PRESETS.items():
            b = Gtk.Button(label=L(*p["name"])); b.connect("clicked", lambda _b, k=k: self.take_preset(k))
            box.pack_start(group(L(*p["name"]), row(L("Use this look", "استفاده از این ظاهر"), b)), False, False, 0)

    def take_preset(self, k):
        self.look = E.from_preset(k); self.mark(); self.status.set_text(L("Look chosen - press Apply.", "ظاهر انتخاب شد - «اعمال» را بزن."))

    def pg_colors(self, box):
        sw = Gtk.Box(spacing=8)
        for k, c in SWATCH.items():
            b = Gtk.Button(); lab = Gtk.Label(); lab.set_markup("<span foreground='%s' size='x-large'>●</span> %s" % (c, GLib.markup_escape_text(L(*NAMES[k])))); b.add(lab)
            b.connect("clicked", lambda _b, k=k: self.set("accent", k)); sw.pack_start(b, False, False, 0)
        cb = Gtk.ColorButton(); rgba = Gdk.RGBA(); rgba.parse(self.look["custom"]); cb.set_rgba(rgba)
        def pick(w):
            c = w.get_rgba(); self.look["custom"] = "#%02x%02x%02x" % (int(c.red * 255), int(c.green * 255), int(c.blue * 255)); self.set("accent", "custom")
        cb.connect("color-set", pick)
        box.pack_start(group(L("Accent colour", "رنگ اصلی"), note(L("Buttons, selections, progress bars, window frames and the panel follow this colour.", "دکمه‌ها، انتخاب‌ها، نوار پیشرفت، قاب پنجره‌ها و پنل از این رنگ پیروی می‌کنند.")),
                                  sw, row(L("Any colour", "هر رنگ دیگر"), cb)), False, False, 0)

    def pg_windows(self, box):
        l = self.look
        box.pack_start(group(L("Shape", "شکل"), scale_row(L("Corner radius", "گردی گوشه‌ها"), 0, 24, 1, l["radius"], lambda v: self.set("radius", v), " px"),
                             combo_row(L("Window buttons", "دکمه‌های پنجره"), (("right", L("Right (Windows style)", "راست")), ("left", L("Left (macOS style)", "چپ"))), l["buttons"], lambda v: self.set("buttons", v)),
                             combo_row(L("Title position", "جای عنوان"), (("left", L("Left", "چپ")), ("center", L("Centre", "وسط")), ("right", L("Right", "راست"))), l["title_align"], lambda v: self.set("title_align", v))), False, False, 0)
        box.pack_start(group(L("Effects", "جلوه‌ها"), sw_row(L("Shadows", "سایه"), l["shadow"], lambda v: self.set("shadow", v)),
                             scale_row(L("Shadow size", "اندازهٔ سایه"), 0, 40, 1, l["shadow_size"], lambda v: self.set("shadow_size", v), " px"),
                             sw_row(L("Blur behind windows", "تاری پشت پنجره"), l["blur"], lambda v: self.set("blur", v), L("Needs a graphics card driver; slower on weak PCs.", "به درایور کارت گرافیک نیاز دارد؛ روی سیستم ضعیف کندتر است.")),
                             scale_row(L("Blur strength", "شدت تاری"), 1, 10, 1, l["blur_strength"], lambda v: self.set("blur_strength", v)),
                             scale_row(L("Unfocused windows", "پنجره‌های غیرفعال (شفافیت)"), 60, 100, 1, l["inactive_opacity"], lambda v: self.set("inactive_opacity", v), " %"),
                             combo_row(L("Animations", "انیمیشن‌ها"), (("smooth", L("Smooth", "نرم")), ("fast", L("Fast", "سریع")), ("off", L("Off", "خاموش"))), l["anim"], lambda v: self.set("anim", v))), False, False, 0)

    def pg_panel(self, box):
        l = self.look
        box.pack_start(group(L("Panel", "پنل"), combo_row(L("Style", "حالت"), (("bar", L("Full-width bar", "نوار کامل")), ("island", L("Floating island", "جزیرهٔ شناور")), ("dock", L("Small dock", "داک کوچک"))), l["panel_style"], lambda v: self.set("panel_style", v)),
                             combo_row(L("Position", "جایگاه"), (("bottom", L("Bottom", "پایین")), ("top", L("Top", "بالا"))), l["panel_pos"], lambda v: self.set("panel_pos", v)),
                             scale_row(L("Height", "ارتفاع"), 24, 64, 1, l["panel_size"], lambda v: self.set("panel_size", v), " px"),
                             scale_row(L("Opacity", "شفافیت"), 30, 100, 1, l["panel_opacity"], lambda v: self.set("panel_opacity", v), " %")), False, False, 0)
        fc = Gtk.FileChooserButton(title=L("Start button picture", "تصویر دکمهٔ استارت"), action=Gtk.FileChooserAction.OPEN)
        flt = Gtk.FileFilter(); flt.set_name("PNG / SVG / JPG")
        for pat in ("*.png", "*.svg", "*.jpg", "*.jpeg"): flt.add_pattern(pat)
        fc.add_filter(flt)
        if l["start_icon"]: fc.set_filename(l["start_icon"])
        fc.connect("file-set", lambda w: self.set("start_icon", w.get_filename() or ""))
        rb = Gtk.Button(label=L("LMG logo", "لوگوی LMG")); rb.connect("clicked", lambda _b: (fc.unselect_all(), self.set("start_icon", "")))
        h = Gtk.Box(spacing=6); h.pack_start(fc, False, False, 0); h.pack_start(rb, False, False, 0)
        box.pack_start(group(L("Start menu", "منوی استارت"), row(L("Start button picture", "تصویر دکمهٔ استارت"), h),
                             scale_row(L("Menu opacity", "شفافیت منو"), 40, 100, 1, l["menu_opacity"], lambda v: self.set("menu_opacity", v), " %")), False, False, 0)

    def pg_tiling(self, box):
        l = self.look
        box.pack_start(group(L("Automatic tiling", "تایلینگ خودکار"),
                             note(L("Windows share the screen automatically, like a tiling window manager. A new window splits the focused one, closing a window gives its room back, drag a window onto another to swap, drag an edge to resize. Super+T on/off, Super+arrows focus, Super+Shift+arrows swap, Super+Ctrl+arrows resize, Super+F floats one window.",
                                    "پنجره‌ها خودکار صفحه را بین هم تقسیم می‌کنند، مثل مدیر پنجرهٔ تایلینگ. Super+T روشن/خاموش، Super+جهت‌ها جابه‌جایی فوکوس، Super+Shift+جهت‌ها جابه‌جایی پنجره، Super+Ctrl+جهت‌ها تغییر اندازه، Super+F شناور کردن یک پنجره. پنجرهٔ جدید پنجرهٔ فعال را نصف می‌کند، با بسته شدن پنجره جایش پر می‌شود، کشیدن پنجره روی پنجرهٔ دیگر جابه‌جا می‌کند و کشیدن لبه اندازه را عوض می‌کند.")),
                             sw_row(L("Tiling", "تایلینگ"), l["tiling"], lambda v: self.set("tiling", v)),
                             combo_row(L("Layout", "چیدمان"), (("dwindle", L("Dynamic (like Hyprland)", "پویا (مثل Hyprland)")), ("columns", L("Columns", "ستونی")), ("rows", L("Rows", "ردیفی"))), l["tile_layout"], lambda v: self.set("tile_layout", v)),
                             scale_row(L("Gap between windows", "فاصلهٔ بین پنجره‌ها"), 0, 40, 1, l["gaps_in"], lambda v: self.set("gaps_in", v), " px"),
                             scale_row(L("Gap to the screen edge", "فاصله از لبهٔ صفحه"), 0, 60, 1, l["gaps_out"], lambda v: self.set("gaps_out", v), " px")), False, False, 0)

    def pg_mouse(self, box):
        l = self.look; th = cursor_themes()
        box.pack_start(group(L("Mouse pointer", "اشاره‌گر موس"), combo_row(L("Pointer theme", "تم اشاره‌گر"), [(n, n) for n in th], l["cursor"], lambda v: self.set("cursor", v)),
                             scale_row(L("Pointer size", "اندازهٔ اشاره‌گر"), 16, 64, 4, l["cursor_size"], lambda v: self.set("cursor_size", v), " px"),
                             note(L("More pointer themes: copy them to ~/.icons and they show up here.", "تم‌های بیشتر: در ~/.icons کپی کن تا اینجا نشان داده شوند."))), False, False, 0)

    def pg_boot(self, box):
        l = self.look
        opts = [(k, L(*NAMES[k])) for k in E.ACCENTS]
        box.pack_start(group(L("Boot and shutdown screens", "صفحهٔ بوت و خاموشی"),
                             note(L("Colour of the animation you see while the system starts and shuts down. This needs the administrator password.", "رنگ انیمیشنی که هنگام روشن و خاموش شدن می‌بینی. به رمز مدیر نیاز دارد.")),
                             combo_row(L("Boot / shutdown animation", "انیمیشن بوت و خاموشی"), opts, l["boot"], lambda v: self.set("boot", v)),
                             combo_row(L("Start menu (GRUB) colours", "رنگ منوی انتخاب سیستم (GRUB)"), opts, l["grub"], lambda v: self.set("grub", v)),
                             note("🔒 " + L('The system name stays "LMG OS" in the boot menu and on every screen.', 'نام سیستم همیشه «LMG OS» می‌ماند، در منوی بوت و همه جا.'))), False, False, 0)

def main():
    s = load_settings(); init_i18n(s); load_css()
    w = Win(); w.connect("destroy", Gtk.main_quit); Gtk.main()

if __name__ == "__main__":
    main()
