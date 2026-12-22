#!/usr/bin/python3
"""LMG Customize: change how the whole desktop looks. Colours, windows, panel, start menu, tiling, mouse, boot and shutdown screens.
The name "LMG OS" is part of the system and cannot be changed here (GRUB entry, boot screen, About)."""
import os, subprocess, sys
_D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, _D); sys.path.insert(0, _D + "/modules"); sys.path.insert(0, "/usr/lib/lmg"); sys.path.insert(0, "/usr/lib/lmg/modules")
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
        import lmgui
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.add(root)
        body = Gtk.Box(spacing=0); root.pack_start(body, True, True, 0)
        self.stack = lmgui.content_area(Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)); self.stack.set_hhomogeneous(False)
        self.nav = lmgui.NavList(lambda k: (self.stack.set_visible_child_name(k), self.nav.active(k)))
        side, _s = lmgui.sidebar("LMG Customize", L("Make it yours", "مال خودت کن"), self.nav, None, footer="LMG OS " + VERSION, icon_name="lmg-customize")
        side.set_size_request(250, -1); body.pack_start(side, False, False, 0); body.pack_start(self.stack, True, True, 0)
        PAGES_ = (("presets", L("Looks", "ظاهرهای آماده"), self.pg_presets, "applications-graphics-symbolic", "purple", L("Ready-made looks you can apply in one click.", "ظاهرهای آماده با یک کلیک.")),
                  ("colors", L("Colours", "رنگ‌ها"), self.pg_colors, "applications-graphics-symbolic", "purple", L("The accent colour of windows, folders and the desktop.", "رنگ اصلی پنجره‌ها، پوشه‌ها و دسکتاپ.")),
                  ("windows", L("Windows", "پنجره‌ها"), self.pg_windows, "window-new-symbolic", "purple", L("Frame, buttons, corners and shadows.", "قاب، دکمه‌ها، گوشه‌ها و سایه.")),
                  ("panel", L("Panel & Start menu", "پنل و منوی استارت"), self.pg_panel, "view-continuous-symbolic", "purple", L("The taskbar and the Start menu.", "نوار وظیفه و منوی استارت.")),
                  ("icons", L("Icons & menu colours", "آیکن‌ها و رنگ منو"), self.pg_icons, "emblem-photos-symbolic", "purple", L("Icon style and menu colours.", "سبک آیکن‌ها و رنگ منوها.")),
                  ("fonts", L("Fonts & desktop", "فونت و دسکتاپ"), self.pg_fonts, "font-x-generic-symbolic", "purple", L("Fonts and how the desktop looks.", "فونت‌ها و ظاهر دسکتاپ.")),
                  ("sidebar", L("Sidebar", "سایدبار"), self.pg_sidebar, "view-sidebar-symbolic", "purple", L("The side panel and its widgets.", "پنل کناری و ویجت‌ها.")),
                  ("tiling", L("Tiling", "تایلینگ"), self.pg_tiling, "view-grid-symbolic", "purple", L("Tile windows automatically.", "چیدن خودکار پنجره‌ها.")),
                  ("mouse", L("Mouse", "موس"), self.pg_mouse, "input-mouse-symbolic", "purple", L("Pointer and cursor theme.", "اشاره‌گر و تم نشانگر.")),
                  ("boot", L("Boot & shutdown", "بوت و خاموشی"), self.pg_boot, "system-shutdown-symbolic", "purple", L("Boot menu, start-up and shutdown screens.", "منوی بوت و صفحهٔ روشن و خاموش شدن.")))
        for key, title_, fn, icon, col, sub in PAGES_:
            self.nav.item(key, icon, title_, col)
            sw = Gtk.ScrolledWindow(); inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
            for m in ("top", "bottom"): getattr(inner, "set_margin_" + m)(26)
            for m in ("start", "end"): getattr(inner, "set_margin_" + m)(28)
            sw.add(inner); fn(inner); lmgui.decorate(inner, lmgui.gl(key, icon), col, title_, sub); self.stack.add_named(sw, key)
        bar = Gtk.Box(spacing=8)
        self.status = Gtk.Label(label="", xalign=0); self.status.get_style_context().add_class("lmg-sub"); bar.pack_start(self.status, True, True, 0)
        lock = Gtk.Label(label="🔒 " + L('The name "LMG OS" is part of the system and stays.', 'نام «LMG OS» بخشی از سیستم است و ثابت می‌ماند.')); lock.get_style_context().add_class("lmg-sub")
        bar.pack_start(lock, False, False, 8)
        self.btn_rev = Gtk.Button(label=L("Revert", "برگرداندن")); self.btn_rev.connect("clicked", self.revert)
        self.btn_apply = Gtk.Button(label=L("Apply", "اعمال")); self.btn_apply.get_style_context().add_class("suggested-action"); self.btn_apply.connect("clicked", self.apply)
        bar.pack_end(self.btn_apply, False, False, 0); bar.pack_end(self.btn_rev, False, False, 0)
        bar.get_style_context().add_class("lmg-actionbar"); root.pack_start(bar, False, False, 0)
        scrollable_window(self); self.show_all(); self.nav.active('presets'); self.mark()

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
        grid = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True, column_spacing=14, row_spacing=14, max_children_per_line=3, min_children_per_line=1)
        grid.set_halign(Gtk.Align.START)
        for k, p in E.PRESETS.items():
            look = E.from_preset(k)
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6); card.get_style_context().add_class("lmg-card")
            for m in ("start", "end", "top", "bottom"): getattr(card, "set_margin_" + m)(8)
            card.pack_start(self.preview(look), False, False, 0)
            card.pack_start(Gtk.Label(label=L(*p["name"]), xalign=0.5), False, False, 0)
            b = Gtk.Button(label=L("Use this look", "استفاده از این ظاهر")); b.connect("clicked", lambda _b, k=k: self.take_preset(k)); card.pack_start(b, False, False, 0)
            grid.add(card)
        box.pack_start(grid, False, False, 0)

    def preview(self, look):
        """A small drawing of the look: wallpaper, one window (corner radius), and the panel in its real shape."""
        import cairo, math
        da = Gtk.DrawingArea(); da.set_size_request(200, 120)
        a = E.accent_pair(look)[0]; rad = look["radius"]; pr = E.panel_radius(look); style = look["panel_style"]; top = look["panel_pos"] == "top"
        def rgb(h): return tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
        def rr(c, x, y, w, h, r):
            r = max(0, min(r, w / 2, h / 2))
            c.new_sub_path(); c.arc(x + w - r, y + r, r, -math.pi / 2, 0); c.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
            c.arc(x + r, y + h - r, r, math.pi / 2, math.pi); c.arc(x + r, y + r, r, math.pi, 1.5 * math.pi); c.close_path()
        def draw(w_, c):
            W, H = 200, 120; ar, ag, ab = rgb(a)
            rr(c, 0, 0, W, H, 8); c.clip()
            g = cairo.LinearGradient(0, 0, W, H); g.add_color_stop_rgb(0, 0.05, 0.08, 0.16); g.add_color_stop_rgb(1, ar * .55, ag * .55, ab * .55); c.set_source(g); c.paint()
            ph = {"bar": 14, "island": 14, "dock": 16}[style]; margin = 0 if style == "bar" else 6
            py = 0 if (top and style == "bar") else (margin if top else H - ph - margin)
            wy = ph + 8 if top else 10
            c.set_source_rgb(0.93, 0.95, 0.98); rr(c, 28, wy, 144, 64, rad * .8); c.fill()
            c.set_source_rgb(ar, ag, ab); rr(c, 28, wy, 144, 12, rad * .8); c.fill(); c.rectangle(28, wy + 6, 144, 6); c.fill()
            c.set_source_rgb(0.04, 0.07, 0.13)
            if style == "bar": c.rectangle(0, py, W, ph)
            elif style == "island": rr(c, 10, py, W - 20, ph, pr * .7)
            else: rr(c, 55, py, 90, ph, pr * .7)
            c.fill_preserve(); c.set_source_rgb(ar, ag, ab); c.set_line_width(1); c.stroke()
            for i in range(3):
                c.set_source_rgb(ar, ag, ab); c.arc(70 + i * 20 if style == "dock" else 20 + i * 18, py + ph / 2, 3, 0, 2 * math.pi); c.fill()
        da.connect("draw", draw)
        return da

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
        box.pack_start(group(L("Window colours", "رنگ پنجره‌ها"),
                             note(L("Title bars and window frames can have a colour of their own, different from the accent colour.", "نوار عنوان و قاب پنجره‌ها می‌تواند رنگ جدا از رنگ اصلی داشته باشد.")),
                             row(L("Window frame colour", "رنگ قاب پنجره"), self.colour_button("win_accent", "#2d8cff")),
                             row(L("Title font", "فونت عنوان پنجره"), self.font_button("title_font"))), False, False, 0)
        box.pack_start(group(L("Effects", "جلوه‌ها"), sw_row(L("Shadows", "سایه"), l["shadow"], lambda v: self.set("shadow", v)),
                             scale_row(L("Shadow size", "اندازهٔ سایه"), 0, 40, 1, l["shadow_size"], lambda v: self.set("shadow_size", v), " px"),
                             sw_row(L("Blur behind windows", "تاری پشت پنجره"), l["blur"], lambda v: self.set("blur", v), L("Needs a graphics card driver; slower on weak PCs.", "به درایور کارت گرافیک نیاز دارد؛ روی سیستم ضعیف کندتر است.")),
                             scale_row(L("Blur strength", "شدت تاری"), 1, 10, 1, l["blur_strength"], lambda v: self.set("blur_strength", v)),
                             scale_row(L("Unfocused windows", "پنجره‌های غیرفعال (شفافیت)"), 60, 100, 1, l["inactive_opacity"], lambda v: self.set("inactive_opacity", v), " %"),
                             combo_row(L("Animations", "انیمیشن‌ها"), (("smooth", L("Smooth", "نرم")), ("fast", L("Fast", "سریع")), ("off", L("Off", "خاموش"))), l["anim"], lambda v: self.set("anim", v))), False, False, 0)

    def _taskbar_card(self):
        import taskbar_ui
        s = load_settings(); return taskbar_ui.build(s, lambda: save_settings(s))

    def pg_panel(self, box):
        l = self.look
        box.pack_start(group(L("Panel", "پنل"), combo_row(L("Style", "حالت"), (("bar", L("Full-width bar", "نوار کامل")), ("island", L("Floating island", "جزیرهٔ شناور")), ("dock", L("Small dock", "داک کوچک"))), l["panel_style"], lambda v: self.set("panel_style", v)),
                             combo_row(L("Position", "جایگاه"), (("bottom", L("Bottom", "پایین")), ("top", L("Top", "بالا"))), l["panel_pos"], lambda v: self.set("panel_pos", v)),
                             scale_row(L("Height", "ارتفاع"), 24, 64, 1, l["panel_size"], lambda v: self.set("panel_size", v), " px"),
                             scale_row(L("Opacity", "شفافیت"), 30, 100, 1, l["panel_opacity"], lambda v: self.set("panel_opacity", v), " %")), False, False, 0)
        box.pack_start(self._taskbar_card(), False, False, 0)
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

    def colour_button(self, key, fallback):
        cb = Gtk.ColorButton(); c = Gdk.RGBA(); c.parse(self.look[key] or fallback); cb.set_rgba(c)
        def pick(w):
            x = w.get_rgba(); self.set(key, "#%02x%02x%02x" % (int(x.red * 255), int(x.green * 255), int(x.blue * 255)))
        cb.connect("color-set", pick)
        rb = Gtk.Button(label=L("Default", "پیش‌فرض")); rb.connect("clicked", lambda _b: (self.set(key, "" if key != "panel_color" else E.DEFAULT[key]), (lambda cc: (cc.parse(self.look[key] or fallback), cb.set_rgba(cc)))(Gdk.RGBA())))
        h = Gtk.Box(spacing=6); h.pack_start(cb, False, False, 0); h.pack_start(rb, False, False, 0); return h

    def pg_icons(self, box):
        l = self.look
        box.pack_start(group(L("Icons", "آیکن‌ها"), combo_row(L("Icon theme", "تم آیکن"), [(n, n) for n in E.installed_icon_themes()], l["icon_theme"], lambda v: self.set("icon_theme", v)),
                             sw_row(L("Icons follow the accent colour", "آیکن‌ها از رنگ اصلی پیروی کنند"), l["icon_tint"], lambda v: self.set("icon_tint", v), L("Only for the LMG-Neon icons.", "فقط برای آیکن‌های LMG-Neon."))), False, False, 0)
        apps = sorted([(a.get_id(), a.get_display_name()) for a in Gio.AppInfo.get_all() if a.should_show() and a.get_id() and a.get_id().endswith(".desktop")], key=lambda x: x[1].lower())
        combo = Gtk.ComboBoxText()
        for i, n in apps: combo.append(i, n)
        if apps: combo.set_active(0)
        fc = Gtk.FileChooserButton(title=L("Picture for this app", "تصویر این برنامه"), action=Gtk.FileChooserAction.OPEN)
        flt = Gtk.FileFilter(); flt.set_name("PNG / SVG / JPG")
        for pat in ("*.png", "*.svg", "*.jpg", "*.jpeg"): flt.add_pattern(pat)
        fc.add_filter(flt)
        def chosen(_w):
            did, f = combo.get_active_id(), fc.get_filename()
            if did and f: ai = dict(self.look["app_icons"]); ai[did] = f; self.set("app_icons", ai); self.refresh_icons()
        fc.connect("file-set", chosen)
        self.icon_list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        h = Gtk.Box(spacing=6); h.pack_start(combo, True, True, 0); h.pack_start(fc, False, False, 0)
        box.pack_start(group(L("Picture of your own for an app", "تصویر دلخواه برای یک برنامه"), note(L("Pick an app, then a picture. The app keeps working as before; only its icon changes.", "یک برنامه و بعد یک تصویر انتخاب کن. برنامه مثل قبل کار می‌کند و فقط آیکنش عوض می‌شود.")), h, self.icon_list), False, False, 0)
        self.refresh_icons()
        box.pack_start(group(L("Start menu & panel colours", "رنگ منوی استارت و پنل"),
                             row(L("Menu background", "پس‌زمینهٔ منو"), self.colour_button("menu_bg", "#0b1222")),
                             row(L("Menu text", "رنگ نوشته‌های منو"), self.colour_button("menu_text", "#e6efff")),
                             scale_row(L("Menu corner radius", "گردی گوشهٔ منو"), 0, 24, 1, l["menu_radius"], lambda v: self.set("menu_radius", v), " px"),
                             row(L("Panel colour", "رنگ پنل"), self.colour_button("panel_color", "#0a1221"))), False, False, 0)

    def font_button(self, key):
        fb = Gtk.FontButton(); fb.set_use_font(False); fb.set_show_size(False)
        if self.look[key]: fb.set_font(self.look[key])
        fb.connect("font-set", lambda w: self.set(key, (w.get_font() or "").rsplit(" ", 1)[0] if (w.get_font() or "").rsplit(" ", 1)[-1].isdigit() else (w.get_font() or "")))
        rb = Gtk.Button(label=L("Default", "پیش‌فرض")); rb.connect("clicked", lambda _b: self.set(key, ""))
        h = Gtk.Box(spacing=6); h.pack_start(fb, False, False, 0); h.pack_start(rb, False, False, 0); return h

    def pic_button(self, key, title_):
        fc = Gtk.FileChooserButton(title=title_, action=Gtk.FileChooserAction.OPEN); flt = Gtk.FileFilter(); flt.set_name("PNG / JPG / SVG / WEBP")
        for pat in ("*.png", "*.jpg", "*.jpeg", "*.svg", "*.webp"): flt.add_pattern(pat)
        fc.add_filter(flt)
        if self.look[key]: fc.set_filename(self.look[key])
        fc.connect("file-set", lambda w: self.set(key, w.get_filename() or ""))
        return fc

    def pg_fonts(self, box):
        l = self.look
        box.pack_start(group(L("Fonts", "فونت‌ها"), row(L("Interface font", "فونت برنامه‌ها"), self.font_button("font")),
                             scale_row(L("Font size", "اندازهٔ فونت"), 8, 18, 1, l["font_size"], lambda v: self.set("font_size", v), " pt"),
                             row(L("Monospace font (terminal, code)", "فونت ترمینال و کد"), self.font_button("mono_font"))), False, False, 0)
        box.pack_start(group(L("Wallpaper", "تصویر زمینه"), row(L("Picture", "تصویر"), self.pic_button("wallpaper", L("Wallpaper", "تصویر زمینه"))),
                             combo_row(L("Fit", "نحوهٔ نمایش"), (("1", L("Centred", "وسط")), ("2", L("Tiled", "موزاییکی")), ("3", L("Stretched", "کشیده")), ("4", L("Scaled", "متناسب")), ("5", L("Zoomed (fills the screen)", "پر کردن صفحه"))), str(l["wallpaper_style"]), lambda v: self.set("wallpaper_style", int(v)))), False, False, 0)
        box.pack_start(group(L("Desktop icons & folders", "آیکن‌های دسکتاپ و پوشه‌ها"), scale_row(L("Desktop icon size", "اندازهٔ آیکن‌های دسکتاپ"), 32, 96, 4, l["desk_icon_size"], lambda v: self.set("desk_icon_size", v), " px"),
                             note(L("Folder icons can have their own colour (needs the LMG-Neon icon theme).", "آیکن پوشه‌ها می‌تواند رنگ جدا داشته باشد (با تم آیکن LMG-Neon).")),
                             row(L("Folder colour", "رنگ پوشه‌ها"), self.colour_button("folder_color", "#2d8cff"))), False, False, 0)

    def pg_sidebar(self, box):
        l = self.look
        box.pack_start(group(L("Sidebar look", "ظاهر سایدبار"), note(L("Transparency, rounded corners and colour of the sidebar. Press Apply; the sidebar restarts by itself.", "شفافیت، گردی گوشه‌ها و رنگ سایدبار. «اعمال» را بزن؛ سایدبار خودش دوباره بالا می‌آید.")),
                             scale_row(L("Opacity", "شفافیت"), 40, 100, 1, l["sb_opacity"], lambda v: self.set("sb_opacity", v), " %"),
                             scale_row(L("Corner radius", "گردی گوشه‌ها"), 0, 28, 1, l["sb_radius"], lambda v: self.set("sb_radius", v), " px"),
                             row(L("Colour", "رنگ"), self.colour_button("sb_color", "#080e1c"))), False, False, 0)
        b = Gtk.Button(label=L("Choose widgets, side and width...", "انتخاب ویجت‌ها، سمت و عرض...")); b.connect("clicked", lambda *_: launch_app(["lmg-sidebar-edit"]))
        box.pack_start(group(L("Widgets", "ویجت‌ها"), note(L("Which widgets show in the sidebar or on the desktop, their order, the side and the width.", "کدام ویجت‌ها در سایدبار یا روی دسکتاپ باشند، ترتیب، سمت و عرض.")), row(L("Sidebar widgets", "ویجت‌های سایدبار"), b)), False, False, 0)

    def refresh_icons(self):
        for c in self.icon_list.get_children(): self.icon_list.remove(c)
        for did, path in self.look["app_icons"].items():
            b = Gtk.Button(label=L("Remove", "حذف")); b.connect("clicked", lambda _b, did=did: self.drop_icon(did))
            self.icon_list.pack_start(row(did.replace(".desktop", "") + "  -  " + os.path.basename(path), b), False, False, 0)
        self.icon_list.show_all()

    def drop_icon(self, did):
        ai = dict(self.look["app_icons"]); ai.pop(did, None); self.set("app_icons", ai); self.refresh_icons()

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
