"""More LMG Settings pages: About, Display, Taskbar, Desktop, Windows, Power, Screenshot. Everything is written through xfconf, so it applies at once and survives updates."""
import os, platform, re, shutil, subprocess
from lmgcommon import *
import lmgcommon
from gi.repository import GdkPixbuf

def L(en, fa):
    """Text in the current interface language (these pages carry their own English/Persian strings)."""
    try: lang = lmgcommon.current_language()
    except Exception: lang = "en"
    return lmgcommon._rtl(fa) if lang == "fa" else en

# ---------- xfconf helpers ----------
def xget(ch, prop, default=None):
    try:
        r = subprocess.run(["xfconf-query", "-c", ch, "-p", prop], capture_output=True, text=True, timeout=4)
        return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() != "" else default
    except Exception: return default

def xset(ch, prop, typ, val):
    if isinstance(val, bool): val = "true" if val else "false"
    try: subprocess.run(["xfconf-query", "-c", ch, "-p", prop, "-n", "-t", typ, "-s", str(val)], capture_output=True, timeout=4)
    except Exception as e: print("lmg: xfconf set failed", prop, e)

def xbool(ch, prop, default=False):
    v = xget(ch, prop); return default if v is None else v == "true"

def xint(ch, prop, default=0):
    try: return int(float(xget(ch, prop, default)))
    except Exception: return default

def plugin_of(kind):
    try:
        out = subprocess.run(["xfconf-query", "-c", "xfce4-panel", "-lv"], capture_output=True, text=True, timeout=4).stdout
        for ln in out.splitlines():
            m = re.match(r"/plugins/(plugin-\d+)\s+%s$" % kind, ln.strip())
            if m: return m.group(1)
    except Exception: pass
    return None

# ---------- little widgets ----------
def sw_row(label, active, cb, sub=None):
    sw = Gtk.Switch(active=bool(active), valign=Gtk.Align.CENTER); sw.connect("notify::active", lambda w, _p: cb(w.get_active()))
    return row(label, sw, sub)

def row(label, widget, sub=None):
    h = Gtk.Box(spacing=12)
    left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2); left.set_valign(Gtk.Align.CENTER)
    left.pack_start(Gtk.Label(label=label, xalign=0, wrap=True), False, False, 0)
    if sub:
        s = Gtk.Label(label=sub, xalign=0, wrap=True); s.get_style_context().add_class("lmg-sub"); left.pack_start(s, False, False, 0)
    widget.set_valign(Gtk.Align.CENTER); h.pack_start(left, True, True, 0); h.pack_end(widget, False, False, 0); h.set_margin_top(3); h.set_margin_bottom(3); return h

def combo_row(label, options, current, cb, sub=None):
    c = Gtk.ComboBoxText()
    for k, name in options: c.append(str(k), name)
    c.set_active_id(str(current)) if str(current) in [str(k) for k, _ in options] else c.set_active(0)
    c.connect("changed", lambda w: cb(w.get_active_id())); return row(label, c, sub)

def scale_row(label, lo, hi, step, current, cb, unit="", sub=None):
    sc = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, lo, hi, step); sc.set_value(current); sc.set_draw_value(True); sc.set_size_request(220, -1)
    sc.set_value_pos(Gtk.PositionType.RIGHT); sc.connect("format-value", lambda s, v: "%d%s" % (v, unit))
    tid = {"id": 0}
    def changed(s):               # apply once the slider rests, not on every pixel
        if tid["id"]: GLib.source_remove(tid["id"])
        tid["id"] = GLib.timeout_add(350, lambda: (cb(int(s.get_value())), tid.update(id=0), False)[2])
    sc.connect("value-changed", changed); return row(label, sc, sub)

def title(txt):
    l = Gtk.Label(label=txt, xalign=0); l.get_style_context().add_class("lmg-title"); return l

def note(txt, cls="lmg-sub"):
    l = Gtk.Label(label=txt, xalign=0, wrap=True); l.get_style_context().add_class(cls); return l

def group(heading_text, *rows):
    b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12); b.pack_start(title(heading_text), False, False, 0)
    for r in rows: b.pack_start(r, False, False, 0)
    return card(b)

def button_row(label, text, cmd, sub=None):
    b = Gtk.Button(label=text); b.connect("clicked", lambda _b: spawn(cmd)); return row(label, b, sub)

# ---------- pages ----------
def page_about():
    def sh(c):
        try: return subprocess.run(c, shell=True, capture_output=True, text=True, timeout=4).stdout.strip()
        except Exception: return ""
    osn = "LMG OS"
    ver = lmgcommon.VERSION
    try:
        for ln in open("/etc/lmg-release"):
            if ln.startswith("VERSION="): ver = ln.split("=", 1)[1].strip().strip('"')
    except Exception: pass
    cpu = sh("grep -m1 'model name' /proc/cpuinfo | cut -d: -f2").strip() or platform.processor()
    mem = sh("awk '/MemTotal/{printf \"%.1f GB\", $2/1048576}' /proc/meminfo")
    st = shutil.disk_usage("/"); disk = "%.0f GB (%.0f GB %s)" % (st.total / 1e9, st.free / 1e9, L("free", "آزاد"))
    gpu = sh("lspci 2>/dev/null | grep -iE 'vga|3d' | head -1 | cut -d: -f3-").strip() or "-"
    up = sh("uptime -p").replace("up ", "")
    data = [(L("Device name", "نام دستگاه"), platform.node()), (L("System", "سیستم"), "%s %s" % (osn, ver)), (L("Build number", "شماره‌ی بیلد"), getattr(lmgcommon, "BUILD", "-")), (L("Base", "پایه"), "Debian 13 (Trixie) · XFCE"),
            (L("Kernel", "هسته"), platform.release()), (L("Processor", "پردازنده"), cpu), (L("Memory", "حافظه"), mem), (L("Graphics", "کارت گرافیک"), gpu),
            (L("Storage", "فضای ذخیره‌سازی"), disk), (L("Running for", "مدت روشن بودن"), up)]
    g = Gtk.Grid(column_spacing=24, row_spacing=8)
    for i, (k, v) in enumerate(data):
        a = Gtk.Label(label=k, xalign=0); a.get_style_context().add_class("lmg-sub"); b = Gtk.Label(label=v, xalign=0, selectable=True, wrap=True)
        g.attach(a, 0, i, 1, 1); g.attach(b, 1, i, 1, 1)
    def copy(_b):
        Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text("\n".join("%s: %s" % kv for kv in data), -1)
    cp = Gtk.Button(label=L("Copy details", "کپی مشخصات")); cp.connect("clicked", copy)
    top = Gtk.Box(spacing=16)
    try:
        pb = GdkPixbuf.Pixbuf.new_from_file_at_size("/usr/share/lmg/branding/logo-main.png", 84, 84); top.pack_start(Gtk.Image.new_from_pixbuf(pb), False, False, 0)
    except Exception: pass
    tb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
    tb.pack_start(title("Logic Mind Grid OS"), False, False, 0); tb.pack_start(note("LMG OS %s · Minesword Team" % ver), False, False, 0); top.pack_start(tb, True, True, 0)
    b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14); b.pack_start(top, False, False, 0); b.pack_start(g, False, False, 0); b.pack_start(cp, False, False, 0)
    links = Gtk.Box(spacing=8)
    for txt, url in (("mineswordteam.github.io/LmgOS", "https://mineswordteam.github.io/LmgOS/"), ("GitHub", "https://github.com/mineswordteam")):
        lb = Gtk.LinkButton.new_with_label(url, txt); links.pack_start(lb, False, False, 0)
    b.pack_start(links, False, False, 0)
    return [card(b)]

def page_display():
    dpi = xint("xsettings", "/Xft/DPI", 96)
    scale = {96: 100, 108: 112, 120: 125, 144: 150, 168: 175, 192: 200}
    cur = min(scale, key=lambda k: abs(k - dpi))
    def set_scale(v):
        d = int(v); xset("xsettings", "/Xft/DPI", "int", d)
    def set_font(v): xset("xsettings", "/Gtk/FontName", "string", v)
    cursor = xint("xsettings", "/Gtk/CursorThemeSize", 24)
    return [group(L("Scale and layout", "مقیاس و چیدمان"),
        combo_row(L("Size of text, apps and icons", "اندازهٔ متن، برنامه‌ها و آیکون‌ها"), [(k, "%d%%" % v) for k, v in scale.items()], cur, set_scale,
                  L("Makes everything bigger or smaller. Some apps need a restart to use it.", "همه‌چیز را بزرگ‌تر یا کوچک‌تر می‌کند. بعضی برنامه‌ها برای اعمال باید دوباره باز شوند.")),
        combo_row(L("Font smoothing", "نرم‌سازی فونت"), [("1", L("On (recommended)", "روشن (پیشنهادی)")), ("0", L("Off", "خاموش"))], xint("xsettings", "/Xft/Antialias", 1), lambda v: xset("xsettings", "/Xft/Antialias", "int", int(v))),
        combo_row(L("Mouse pointer size", "اندازهٔ نشانگر ماوس"), [(24, L("Normal", "معمولی")), (32, L("Large", "بزرگ")), (48, L("Extra large", "خیلی بزرگ")), (64, L("Huge", "عظیم"))], cursor, lambda v: xset("xsettings", "/Gtk/CursorThemeSize", "int", int(v)))),
        group(L("Screens", "نمایشگرها"),
        button_row(L("Resolution, refresh rate, several screens", "وضوح، نرخ تازه‌سازی، چند نمایشگر"), L("Open display settings", "باز کردن تنظیمات نمایشگر"), ["xfce4-display-settings"]))]

def _tb_settings():
    s = load_settings(); return s, (lambda: save_settings(s))

def page_taskbar():
    ch = "xfce4-panel"; P = "/panels/panel-1/"
    pos = xget(ch, P + "position", "p=10;x=0;y=0"); where = "top" if re.match(r"p=[5-8];", pos) else "bottom"
    clock = plugin_of("clock")
    def set_pos(v):
        xset(ch, P + "position", "string", "p=6;x=0;y=0" if v == "top" else "p=10;x=0;y=0")
    fmt = xget(ch, "/plugins/%s/digital-format" % clock, "%R") if clock else "%R"
    return [group(L("Taskbar", "نوار وظیفه"),
        combo_row(L("Position on screen", "جای روی صفحه"), [("bottom", L("Bottom", "پایین")), ("top", L("Top", "بالا"))], where, set_pos),
        combo_row(L("Hide automatically", "پنهان شدن خودکار"), [(0, L("Never", "هرگز")), (1, L("When a window covers it", "وقتی پنجره‌ای رویش بیاید")), (2, L("Always (show on mouse over)", "همیشه (با ماوس نشان داده شود)"))],
                  xint(ch, P + "autohide-behavior", 0), lambda v: xset(ch, P + "autohide-behavior", "uint", int(v))),
        scale_row(L("Height", "ارتفاع"), 30, 80, 2, xint(ch, P + "size", 46), lambda v: xset(ch, P + "size", "uint", v), " px"),
        scale_row(L("Icon size", "اندازهٔ آیکون‌ها"), 16, 56, 2, xint(ch, P + "icon-size", 28), lambda v: xset(ch, P + "icon-size", "uint", v), " px"),
        scale_row(L("Length", "طول نوار"), 40, 100, 5, xint(ch, P + "length", 100), lambda v: xset(ch, P + "length", "double", v), "%"),
        sw_row(L("Dark taskbar", "نوار وظیفهٔ تیره"), xbool(ch, "/panels/dark-mode", True), lambda v: xset(ch, "/panels/dark-mode", "bool", v)),
        sw_row(L("Lock the taskbar (no accidental changes)", "قفل کردن نوار وظیفه"), xbool(ch, P + "position-locked", True), lambda v: xset(ch, P + "position-locked", "bool", v))),
        group(L("Clock", "ساعت"),
        combo_row(L("Time format", "قالب زمان"), [("%R", L("24 hour (14:30)", "۲۴ ساعته (14:30)")), ("%I:%M %p", L("12 hour (2:30 PM)", "۱۲ ساعته (2:30 PM)")), ("%R:%S", L("24 hour with seconds", "۲۴ ساعته با ثانیه"))],
                  fmt, lambda v: clock and xset(ch, "/plugins/%s/digital-format" % clock, "string", v)),
        button_row(L("Date, time zone and network time", "تاریخ، منطقهٔ زمانی و زمان شبکه"), L("Open", "باز کردن"), ["xfce4-terminal", "-e", "bash -c 'timedatectl; echo; echo \"sudo timedatectl set-timezone Asia/Tehran\"; exec bash'"])),
        pinned_group(),
        __import__("taskbar_ui").build(*_tb_settings())]

def pinned_group():
    import taskbar_pins as TP
    rows = []
    for n in TP.SLOTS:
        b = Gtk.Button(label=L("Change…", "تغییر…"))
        lab = Gtk.Label(label=TP.slot_name(n), xalign=0)
        def pick(btn, n=n, lab=lab):
            dlg = Gtk.AppChooserDialog(content_type="application/octet-stream", transient_for=btn.get_toplevel(), modal=True)
            dlg.set_title(L("Choose an app for the taskbar", "یک برنامه برای نوار وظیفه انتخاب کنید"))
            dlg.get_widget().set_show_all(True)
            if dlg.run() == Gtk.ResponseType.OK:
                info = dlg.get_app_info(); f = info.get_filename() if info else None
                if f: TP.set_slot(n, f); lab.set_text(TP.slot_name(n))
            dlg.destroy()
        b.connect("clicked", pick)
        rows.append(row_with(lab, b))
    return group(L("Apps on the taskbar", "برنامه‌های نوار وظیفه"),
        note(L("The four apps next to the start menu. You can also right-click one on the taskbar and choose Properties.", "چهار برنامه کنار منوی شروع. روی هر کدام در نوار وظیفه راست‌کلیک و Properties را هم می‌توانید بزنید.")), *rows)

def row_with(label_widget, widget):
    h = Gtk.Box(spacing=12); h.pack_start(label_widget, True, True, 0); h.pack_end(widget, False, False, 0); return h

def set_fit(v):
    names = ["0"]
    try: names += [ln.split()[0] for ln in subprocess.run(["xrandr", "--query"], capture_output=True, text=True, timeout=4).stdout.splitlines() if " connected" in ln]
    except Exception: pass
    for m in names:
        for ws in range(4): xset("xfce4-desktop", "/backdrop/screen0/monitor%s/workspace%d/image-style" % (m, ws), "int", int(v))

def wall_row():
    b = Gtk.Button(label=L("Choose…", "انتخاب…"))
    def go(_b):
        from lmg_walls import choose_wall
        choose_wall(b.get_toplevel())
    b.connect("clicked", go); return row(L("Choose a wallpaper", "انتخاب تصویر زمینه"), b)

def page_desktop():
    ch = "xfce4-desktop"; s = load_settings()
    def setd(k, v): s[k] = v; save_settings(s)
    return [group(L("Desktop icons", "آیکون‌های دسکتاپ"),
        sw_row(L("Android-style folders on the desktop", "پوشه‌های سبک اندروید روی دسکتاپ"), s.get("desktop_folders", True), lambda v: (setd("desktop_folders", v), spawn(["lmg-desktop-layer"])), L("Group icons by dragging one onto another.", "آیکون‌ها را با کشیدن روی هم در پوشه جمع کنید.")),
        scale_row(L("Icon size", "اندازهٔ آیکون‌ها"), 32, 96, 8, xint(ch, "/desktop-icons/icon-size", 48), lambda v: xset(ch, "/desktop-icons/icon-size", "uint", v), " px"),
        sw_row(L("Show details when I hover an icon", "نمایش اطلاعات وقتی ماوس روی آیکون می‌ماند"), xbool(ch, "/desktop-icons/show-tooltips", True), lambda v: xset(ch, "/desktop-icons/show-tooltips", "bool", v)),
        sw_row(L("Show picture previews", "نمایش پیش‌نمایش تصاویر"), xbool(ch, "/desktop-icons/show-thumbnails", True), lambda v: xset(ch, "/desktop-icons/show-thumbnails", "bool", v)),
        sw_row(L("Open with a single click", "باز کردن با یک کلیک"), xbool(ch, "/desktop-icons/single-click", False), lambda v: xset(ch, "/desktop-icons/single-click", "bool", v))),
        group(L("Special icons", "آیکون‌های ویژه"),
        sw_row(L("Home folder", "پوشهٔ خانگی"), xbool(ch, "/desktop-icons/file-icons/show-home", False), lambda v: xset(ch, "/desktop-icons/file-icons/show-home", "bool", v)),
        sw_row(L("Trash", "سطل زباله"), xbool(ch, "/desktop-icons/file-icons/show-trash", False), lambda v: xset(ch, "/desktop-icons/file-icons/show-trash", "bool", v)),
        sw_row(L("Computer and drives", "رایانه و درایوها"), xbool(ch, "/desktop-icons/file-icons/show-filesystem", False), lambda v: xset(ch, "/desktop-icons/file-icons/show-filesystem", "bool", v)),
        sw_row(L("Connected drives and USB sticks", "درایوها و فلش‌های متصل"), xbool(ch, "/desktop-icons/file-icons/show-removable", True), lambda v: xset(ch, "/desktop-icons/file-icons/show-removable", "bool", v))),
        group(L("Wallpaper", "تصویر زمینه"),
        combo_row(L("Fit", "اندازه‌گیری"), [(5, L("Fill the screen", "پر کردن صفحه")), (4, L("Fit inside", "جا دادن")), (3, L("Stretch", "کشیدن")), (1, L("Centre", "وسط")), (2, L("Tile", "کاشی"))],
                  xint(ch, "/backdrop/screen0/monitor0/workspace0/image-style", 5), set_fit),
        wall_row())]

def page_windows():
    ch = "xfwm4"; G = "/general/"
    layouts = [("O|HMC", L("Buttons on the right (like Windows)", "دکمه‌ها سمت راست (مثل ویندوز)")), ("CHM|O", L("Buttons on the left (like macOS)", "دکمه‌ها سمت چپ (مثل مک)"))]
    cur = xget(ch, G + "button_layout", "O|HMC")
    return [group(L("Window look", "ظاهر پنجره‌ها"),
        combo_row(L("Title bar buttons", "دکمه‌های نوار عنوان"), layouts if cur in dict(layouts) else layouts + [(cur, L("Custom", "سفارشی"))], cur, lambda v: xset(ch, G + "button_layout", "string", v)),
        combo_row(L("Title position", "جای عنوان"), [("center", L("Centre", "وسط")), ("left", L("Left", "چپ")), ("right", L("Right", "راست"))], xget(ch, G + "title_alignment", "center"), lambda v: xset(ch, G + "title_alignment", "string", v)),
        sw_row(L("Show window contents while moving", "نمایش محتوای پنجره هنگام جابه‌جایی"), not xbool(ch, G + "box_move", False), lambda v: xset(ch, G + "box_move", "bool", not v)),
        sw_row(L("Show window contents while resizing", "نمایش محتوای پنجره هنگام تغییر اندازه"), not xbool(ch, G + "box_resize", False), lambda v: xset(ch, G + "box_resize", "bool", not v))),
        group(L("Snapping and layout", "چسبیدن و چیدمان"),
        sw_row(L("Snap windows to screen edges", "چسبیدن پنجره به لبهٔ صفحه"), xbool(ch, G + "snap_to_border", True), lambda v: xset(ch, G + "snap_to_border", "bool", v)),
        sw_row(L("Snap windows to each other", "چسبیدن پنجره‌ها به هم"), xbool(ch, G + "snap_to_windows", False), lambda v: xset(ch, G + "snap_to_windows", "bool", v)),
        sw_row(L("Tile a window by dragging it to a side", "کاشی شدن پنجره با کشیدن به کنار صفحه"), xbool(ch, G + "tile_on_move", True), lambda v: xset(ch, G + "tile_on_move", "bool", v)),
        combo_row(L("Double-click on the title bar", "دابل‌کلیک روی نوار عنوان"), [("maximize", L("Maximize", "تمام‌صفحه")), ("shade", L("Roll up", "جمع کردن")), ("hide", L("Minimize", "کوچک کردن")), ("none", L("Nothing", "هیچ"))],
                  xget(ch, G + "double_click_action", "maximize"), lambda v: xset(ch, G + "double_click_action", "string", v))),
        group(L("Focus and workspaces", "تمرکز و میزهای کار"),
        sw_row(L("Focus follows the mouse", "تمرکز با حرکت ماوس"), not xbool(ch, G + "click_to_focus", True), lambda v: xset(ch, G + "click_to_focus", "bool", not v)),
        sw_row(L("Raise a window when I click it", "بالا آمدن پنجره با کلیک"), xbool(ch, G + "raise_on_click", True), lambda v: xset(ch, G + "raise_on_click", "bool", v)),
        scale_row(L("Number of workspaces", "تعداد میزهای کار"), 1, 8, 1, xint(ch, G + "workspace_count", 2), lambda v: xset(ch, G + "workspace_count", "int", v)),
        sw_row(L("Go around when scrolling workspaces", "چرخیدن میان میزهای کار"), xbool(ch, G + "wrap_workspaces", False), lambda v: xset(ch, G + "wrap_workspaces", "bool", v)))]

def page_power():
    ch = "xfce4-power-manager"; X = "/xfce4-power-manager/"
    mins = [(0, L("Never", "هرگز")), (1, L("1 minute", "۱ دقیقه")), (2, L("2 minutes", "۲ دقیقه")), (5, L("5 minutes", "۵ دقیقه")), (10, L("10 minutes", "۱۰ دقیقه")), (15, L("15 minutes", "۱۵ دقیقه")), (30, L("30 minutes", "۳۰ دقیقه")), (60, L("1 hour", "۱ ساعت"))]
    act = [(1, L("Sleep", "خواب")), (2, L("Hibernate", "خواب زمستانی")), (3, L("Ask me", "از من بپرس")), (4, L("Shut down", "خاموش کردن")), (0, L("Do nothing", "هیچ"))]
    return [group(L("Screen and sleep", "صفحه و خواب"),
        combo_row(L("Turn off the screen after (plugged in)", "خاموش شدن صفحه پس از (به برق وصل)"), mins, xint(ch, X + "dpms-on-ac-off", 10), lambda v: (xset(ch, X + "dpms-enabled", "bool", True), xset(ch, X + "dpms-on-ac-off", "uint", int(v)))),
        combo_row(L("Turn off the screen after (battery)", "خاموش شدن صفحه پس از (باتری)"), mins, xint(ch, X + "dpms-on-battery-off", 5), lambda v: (xset(ch, X + "dpms-enabled", "bool", True), xset(ch, X + "dpms-on-battery-off", "uint", int(v)))),
        combo_row(L("Sleep after (plugged in)", "خواب پس از (به برق وصل)"), mins, xint(ch, X + "inactivity-on-ac", 0), lambda v: xset(ch, X + "inactivity-on-ac", "uint", int(v))),
        combo_row(L("Sleep after (battery)", "خواب پس از (باتری)"), mins, xint(ch, X + "inactivity-on-battery", 15), lambda v: xset(ch, X + "inactivity-on-battery", "uint", int(v)))),
        group(L("Buttons and lid", "دکمه‌ها و درب لپ‌تاپ"),
        combo_row(L("When I press the power button", "وقتی دکمهٔ روشن/خاموش را می‌زنم"), act, xint(ch, X + "power-button-action", 3), lambda v: xset(ch, X + "power-button-action", "uint", int(v))),
        combo_row(L("When I close the lid (plugged in)", "وقتی درب را می‌بندم (به برق وصل)"), act, xint(ch, X + "lid-action-on-ac", 1), lambda v: xset(ch, X + "lid-action-on-ac", "uint", int(v))),
        combo_row(L("When I close the lid (battery)", "وقتی درب را می‌بندم (باتری)"), act, xint(ch, X + "lid-action-on-battery", 1), lambda v: xset(ch, X + "lid-action-on-battery", "uint", int(v)))),
        group(L("More", "بیشتر"), button_row(L("Battery levels and brightness", "سطح باتری و روشنایی"), L("Open power settings", "باز کردن تنظیمات برق"), ["xfce4-power-manager-settings"]))]

def page_screenshot():
    import shotlib
    cur = shotlib.settings()
    def put(k, v):
        d = load_settings(); d[k] = v; save_settings(d)
    folder_btn = Gtk.Button(label=shotlib.target_dir(cur))
    def pick(b):
        dlg = Gtk.FileChooserNative(title=L("Where to save screenshots", "محل ذخیرهٔ اسکرین‌شات‌ها"), action=Gtk.FileChooserAction.SELECT_FOLDER, transient_for=b.get_toplevel())
        dlg.set_current_folder(shotlib.target_dir(shotlib.settings()))
        if dlg.run() == Gtk.ResponseType.ACCEPT:
            f = dlg.get_filename(); put("shot_dir", f); b.set_label(f)
    folder_btn.connect("clicked", pick)
    reset = Gtk.Button(label=L("Pictures folder", "پوشهٔ Pictures"))
    reset.connect("clicked", lambda b: (put("shot_dir", ""), folder_btn.set_label(shotlib.target_dir(shotlib.settings()))))
    fb = Gtk.Box(spacing=8); fb.pack_start(folder_btn, False, False, 0); fb.pack_start(reset, False, False, 0)
    test = Gtk.Button(label=L("Take a screenshot now", "همین حالا اسکرین‌شات بگیر"))
    test.connect("clicked", lambda b: spawn(["lmg-shot", "--delay", "3"]))
    return [group(L("Screenshot", "اسکرین‌شات"),
        note(L("Press PrtSc anywhere to take a screenshot at once. It is saved in your Pictures folder and copied so you can paste it.",
               "در هر جا PrtSc را بزنید تا اسکرین‌شات فوراً گرفته شود. در پوشهٔ Pictures ذخیره و کپی هم می‌شود تا بتوانید جایگذاری کنید.")),
        row(L("Save screenshots in", "ذخیره اسکرین‌شات‌ها در"), fb),
        combo_row(L("File type", "نوع فایل"), [("png", "PNG"), ("jpg", "JPEG")], cur["shot_format"], lambda v: put("shot_format", v),
                  L("PNG is sharper, JPEG is smaller.", "PNG واضح‌تر است و JPEG کم‌حجم‌تر.")),
        combo_row(L("PrtSc takes", "PrtSc می‌گیرد"), [("full", L("The whole screen", "کل صفحه")), ("window", L("The window in front", "پنجرهٔ جلو")), ("region", L("An area I choose", "ناحیه‌ای که انتخاب می‌کنم"))],
                  cur["shot_mode"], lambda v: put("shot_mode", v)),
        combo_row(L("Wait before taking it", "تأخیر پیش از گرفتن"), [(0, L("No wait", "بدون تأخیر")), (3, L("3 seconds", "۳ ثانیه")), (5, L("5 seconds", "۵ ثانیه")), (10, L("10 seconds", "۱۰ ثانیه"))],
                  cur["shot_delay"], lambda v: put("shot_delay", int(v))),
        sw_row(L("Copy to the clipboard", "کپی در کلیپ‌بورد"), cur["shot_clipboard"], lambda v: put("shot_clipboard", v)),
        sw_row(L("Show a message when it is saved", "نمایش پیام پس از ذخیره"), cur["shot_notify"], lambda v: put("shot_notify", v)),
        row(L("Try it", "امتحان کنید"), test)),
        group(L("Shortcuts", "میان‌برها"),
        note(L("PrtSc: as chosen above   |   Alt+PrtSc: the window in front   |   Shift+PrtSc or Win+Shift+S: pick an area (Esc cancels)",
               "PrtSc: طبق انتخاب بالا   |   Alt+PrtSc: پنجرهٔ جلو   |   Shift+PrtSc یا Win+Shift+S: انتخاب ناحیه (Esc لغو می‌کند)")))]

def page_record():
    import lmg_record
    cur = lmg_record.settings()
    def put(k, v):
        d = load_settings(); d[k] = v; save_settings(d)
    folder_btn = Gtk.Button(label=lmg_record.out_path.__globals__["videos_dir"]() if not cur["rec_dir"] else cur["rec_dir"])
    def pick(b):
        dlg = Gtk.FileChooserNative(title=L("Where to save recordings", "محل ذخیرهٔ ضبط‌ها"), action=Gtk.FileChooserAction.SELECT_FOLDER, transient_for=b.get_toplevel())
        if dlg.run() == Gtk.ResponseType.ACCEPT:
            f = dlg.get_filename(); put("rec_dir", f); b.set_label(f)
    folder_btn.connect("clicked", pick)
    start = Gtk.Button(label=L("Start recording", "شروع ضبط"))
    def go(b):
        w = b.get_toplevel(); w.hide()
        def fire():
            spawn(["lmg-record", "start"]); w.destroy(); return False
        GLib.timeout_add(900, fire)
    start.connect("clicked", go)
    return [group(L("Screen recording", "ضبط صفحه"),
        note(L("Press Start: this window closes and recording begins. Press Win+Shift+R again to stop; you will get a message when the video is saved.",
               "دکمهٔ شروع را بزنید: این پنجره بسته می‌شود و ضبط آغاز می‌شود. برای توقف دوباره Win+Shift+R را بزنید؛ پس از ذخیرهٔ ویدیو پیام می‌گیرید.")),
        row(L("Save recordings in", "ذخیرهٔ ضبط‌ها در"), folder_btn),
        combo_row(L("Frames per second", "فریم بر ثانیه"), [(15, "15"), (24, "24"), (30, "30"), (60, "60")], cur["rec_fps"], lambda v: put("rec_fps", int(v))),
        combo_row(L("Quality", "کیفیت"), [("low", L("Small file", "حجم کم")), ("normal", L("Normal", "معمولی")), ("high", L("Best", "بهترین"))], cur["rec_quality"], lambda v: put("rec_quality", v)),
        combo_row(L("Sound", "صدا"), [("none", L("No sound", "بدون صدا")), ("mic", L("Microphone", "میکروفون")), ("system", L("Computer sound", "صدای سیستم")), ("both", L("Both", "هر دو"))], cur["rec_audio"], lambda v: put("rec_audio", v)),
        sw_row(L("Show a message when it starts and is saved", "نمایش پیام هنگام شروع و ذخیره"), cur["rec_notify"], lambda v: put("rec_notify", v)),
        row(L("Start now", "شروع همین حالا"), start))]

def page_touchpad():
    import lmg_touchpad
    cur = lmg_touchpad.settings()
    def put(k, v):
        d = load_settings(); d[k] = v; save_settings(d); spawn(["lmg-touchpad", "apply"])
    rows = []
    if not lmg_touchpad.touchpad_event_nodes():
        rows.append(note(L("No touchpad was found on this computer. The options below apply when one is connected.", "تاچ‌پدی روی این کامپیوتر پیدا نشد. گزینه‌های زیر با وصل‌شدن تاچ‌پد اعمال می‌شود.")))
    rows += [sw_row(L("Tap to click", "کلیک با ضربه"), cur["tp_tap"], lambda v: put("tp_tap", v)),
        sw_row(L("Natural scrolling", "اسکرول طبیعی"), cur["tp_natural"], lambda v: put("tp_natural", v), L("Content follows your fingers, like a phone.", "محتوا مثل گوشی با انگشت حرکت می‌کند.")),
        sw_row(L("Ignore the touchpad while typing", "نادیده‌گرفتن تاچ‌پد هنگام تایپ"), cur["tp_dwt"], lambda v: put("tp_dwt", v)),
        combo_row(L("Right click", "کلیک راست"), [("two", L("Two-finger click", "کلیک دو انگشتی")), ("corner", L("Bottom-right corner", "گوشهٔ پایین-راست"))], cur["tp_rightclick"], lambda v: put("tp_rightclick", v)),
        scale_row(L("Pointer speed", "سرعت اشاره‌گر"), -10, 10, 1, int(round(cur["tp_speed"] * 10)), lambda v: put("tp_speed", int(v) / 10.0))]
    return [group(L("Touchpad", "تاچ‌پد"), *rows),
        group(L("Gestures", "ژست‌ها"),
        sw_row(L("Three-finger gestures", "ژست‌های سه‌انگشتی"), cur["tp_gestures"], lambda v: put("tp_gestures", v)),
        note(L("3 fingers up: all desktops (add a new clean desktop, switch or close).   3 fingers left / right: window to the left / right half.   3 fingers down: maximize, or back to normal size.",
               "۳ انگشت بالا: نمای همهٔ دسکتاپ‌ها (افزودن دسکتاپ تمیز، جابه‌جایی یا بستن).   ۳ انگشت چپ / راست: پنجره نیمهٔ چپ / راست صفحه.   ۳ انگشت پایین: بزرگ‌کردن یا بازگشت به اندازهٔ قبل.")))]

def page_livewall():
    cur = load_settings()
    name = Gtk.Label(label=os.path.basename(cur.get("live_video") or "") or L("No video chosen", "ویدیویی انتخاب نشده"), xalign=0)
    def put(k, v):
        d = load_settings(); d[k] = v; save_settings(d)
    def apply():
        spawn(["lmg-livewall", "restart" if load_settings().get("live_on") else "stop"])
    def pick(b):
        dlg = Gtk.FileChooserNative(title=L("Choose a video", "انتخاب ویدیو"), action=Gtk.FileChooserAction.OPEN, transient_for=b.get_toplevel())
        f = Gtk.FileFilter(); f.set_name("Video"); f.add_mime_type("video/*"); dlg.add_filter(f)
        if dlg.run() == Gtk.ResponseType.ACCEPT:
            put("live_video", dlg.get_filename()); name.set_text(os.path.basename(dlg.get_filename())); apply()
    b = Gtk.Button(label=L("Choose video…", "انتخاب ویدیو…")); b.connect("clicked", pick)
    def toggled(v):
        put("live_on", bool(v)); apply()
    return [group(L("Live wallpaper", "والپیپر زنده"),
        note(L("Play a video of your own behind the icons. Nothing is included with LMG OS and nothing runs while this is off. The video pauses while a window is maximized or full screen, and plays without sound.",
               "یک ویدیوی خودتان را پشت آیکون‌ها پخش کنید. چیزی همراه LMG OS نیست و تا وقتی خاموش است هیچ‌چیز اجرا نمی‌شود. وقتی پنجره‌ای تمام‌صفحه یا بزرگ‌شده است ویدیو متوقف می‌شود و بدون صدا پخش می‌شود.")),
        row_with(name, b),
        sw_row(L("Use the video as wallpaper", "استفاده از ویدیو به‌عنوان والپیپر"), bool(cur.get("live_on")), toggled))]

def page_facelock():
    import face_ui
    return face_ui.page()

PAGES = {"livewall": page_livewall, "touchpad": page_touchpad, "record": page_record, "facelock": page_facelock, "screenshot": page_screenshot, "about": page_about, "display": page_display, "taskbar": page_taskbar, "desktop": page_desktop, "windows": page_windows, "power": page_power}

class Page(PageBase):
    def __init__(self, win=None, section="about"):
        super().__init__(win)
        for w in PAGES[section](): self.box.pack_start(w, False, False, 0)
