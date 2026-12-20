"""LMG Customize engine: one "look" dict -> every file / setting that makes up the desktop's appearance.
Pure Python (no GTK), so it can be tested anywhere. The GUI (lmg_customize.py) only edits the dict and calls apply().
The product name is NOT part of the look: GRUB entry, boot screen text and About always say "LMG OS" (PROTECTED_NAME)."""
import shlex, time, colorsys, json, os, re, shutil, subprocess

PROTECTED_NAME = "LMG OS"
HOME = os.path.expanduser("~")
LOOK_DIR = HOME + "/.config/lmg/look"
SYS_THEME_XFWM = "/usr/share/themes/LMG-Neon/xfwm4"

# name -> (main colour, light colour)
ACCENTS = {
    "blue":   ("#2d8cff", "#19d3ff"),
    "green":  ("#22d36b", "#8dffb8"),
    "red":    ("#ff4d5e", "#ff9aa5"),
    "purple": ("#a05bff", "#d2a8ff"),
    "orange": ("#ff8a2b", "#ffc27a"),
    "pink":   ("#ff4fa3", "#ffa3d0"),
    "teal":   ("#19c9b8", "#7ff0e4"),
}
BLUE_HUE = colorsys.rgb_to_hls(*(int("2d8cff"[i:i + 2], 16) / 255 for i in (0, 2, 4)))[0]

DEFAULT = {
    "accent": "blue", "custom": "#2d8cff",
    "radius": 12,                 # window corner radius, 0..24 px
    "shadow": True, "shadow_size": 18,
    "blur": False, "blur_strength": 5,
    "inactive_opacity": 100,      # 60..100 %
    "anim": "smooth",             # smooth | fast | off
    "border": 2,                  # window border for tiled windows (px, 0..6)
    "buttons": "right",           # right | left
    "title_align": "center",
    "panel_style": "bar",         # bar | island | dock
    "panel_size": 40, "panel_opacity": 100, "panel_pos": "bottom",
    "menu_opacity": 96, "menu_radius": 12, "menu_bg": "", "menu_text": "", "panel_color": "#0a1221",
    "icon_theme": "LMG-Neon", "icon_tint": True, "app_icons": {},
    "start_icon": "",             # path of an image, "" = the LMG logo
    "cursor": "LMG-Cursor", "cursor_size": 24,
    "tiling": False, "gaps_in": 6, "gaps_out": 10, "tile_layout": "dwindle",
    "boot": "blue", "grub": "blue",
    "win_accent": "",             # colour of the window frames/title bars on their own ("" = same as the accent)
    "folder_color": "",           # colour of the folder icons ("" = as the icon theme)
    "font": "", "font_size": 10, "mono_font": "", "title_font": "",       # "" = the system's default font
    "wallpaper": "", "wallpaper_style": 5,                                # 1 centred 2 tiled 3 stretched 4 scaled 5 zoomed
    "desk_icon_size": 48,         # icons on the desktop, 32..96 px
    "sb_opacity": 100, "sb_radius": 0, "sb_color": "",                    # the sidebar: look ("" = the neon gradient)
}

PRESETS = {
    "classic": {"name": ("Classic LMG", "کلاسیک LMG"), "look": {}},
    "tiling":  {"name": ("Tiling Minimal", "تایلینگ مینیمال"),
                "look": {"accent": "teal", "radius": 10, "shadow": False, "panel_style": "island", "panel_size": 32, "panel_pos": "top",
                         "panel_opacity": 85, "tiling": True, "gaps_in": 8, "gaps_out": 12, "border": 2, "buttons": "left", "anim": "fast"}},
    "glass":   {"name": ("Glass", "شیشه‌ای"),
                "look": {"accent": "purple", "radius": 18, "shadow": True, "shadow_size": 26, "blur": True, "blur_strength": 7, "inactive_opacity": 88,
                         "panel_style": "dock", "panel_size": 44, "panel_opacity": 70, "menu_opacity": 82, "menu_radius": 18}},
    "sunset":  {"name": ("Sunset", "غروب"),
                "look": {"accent": "orange", "radius": 14, "shadow": True, "panel_style": "island", "panel_opacity": 92}},
    "mono":    {"name": ("Sharp", "تیز"),
                "look": {"accent": "red", "radius": 0, "shadow": False, "panel_style": "bar", "border": 2, "anim": "off"}},
}

def _clamp(v, lo, hi, default):
    try: return max(lo, min(hi, int(v)))
    except Exception: return default

def normalize(look=None):
    """Complete, validated copy: unknown keys dropped, numbers clamped, bad values replaced by the defaults."""
    l = dict(DEFAULT); src = look or {}
    for k in DEFAULT:
        if k in src: l[k] = src[k]
    for k, lo, hi in (("radius", 0, 24), ("shadow_size", 0, 40), ("blur_strength", 1, 10), ("inactive_opacity", 60, 100), ("border", 0, 6),
                      ("panel_size", 24, 64), ("panel_opacity", 30, 100), ("menu_opacity", 40, 100), ("menu_radius", 0, 24),
                      ("cursor_size", 16, 64), ("gaps_in", 0, 40), ("gaps_out", 0, 60),
                      ("font_size", 8, 18, ), ("wallpaper_style", 1, 5), ("desk_icon_size", 32, 96), ("sb_opacity", 40, 100), ("sb_radius", 0, 28)):
        l[k] = _clamp(l[k], lo, hi, DEFAULT[k])
    for k in ("shadow", "blur", "tiling", "icon_tint"): l[k] = bool(l[k])
    for k in ("win_accent", "folder_color", "sb_color"):
        if l[k] and not re.fullmatch(r"#[0-9a-fA-F]{6}", str(l[k])): l[k] = ""
    for k in ("font", "mono_font", "title_font"):
        l[k] = re.sub(r"[^A-Za-z0-9 _.,+-]", "", str(l[k] or ""))[:48].strip()
    wp = str(l["wallpaper"] or ""); l["wallpaper"] = wp if (wp and os.path.isabs(wp) and wp.lower().endswith((".png", ".jpg", ".jpeg", ".svg", ".webp", ".bmp")) and "\n" not in wp) else ""
    for k in ("menu_bg", "menu_text"):
        if l[k] and not re.fullmatch(r"#[0-9a-fA-F]{6}", str(l[k])): l[k] = ""
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", str(l["panel_color"])): l["panel_color"] = DEFAULT["panel_color"]
    l["icon_theme"] = re.sub(r"[^A-Za-z0-9_. -]", "", str(l["icon_theme"])) or DEFAULT["icon_theme"]
    ai = {}
    if isinstance(l["app_icons"], dict):
        for k, v in l["app_icons"].items():
            if re.fullmatch(r"[A-Za-z0-9_.+-]+\.desktop", str(k)) and isinstance(v, str) and os.path.isabs(v) and v.lower().endswith((".png", ".svg", ".jpg", ".jpeg")): ai[k] = v
    l["app_icons"] = ai
    for k, ok in (("anim", ("smooth", "fast", "off")), ("buttons", ("right", "left")), ("title_align", ("left", "center", "right")),
                  ("panel_style", ("bar", "island", "dock")), ("panel_pos", ("top", "bottom")), ("tile_layout", ("dwindle", "columns", "rows"))):
        if l[k] not in ok: l[k] = DEFAULT[k]
    if l["accent"] != "custom" and l["accent"] not in ACCENTS: l["accent"] = "blue"
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", str(l["custom"])): l["custom"] = DEFAULT["custom"]
    for k in ("boot", "grub"):
        if l[k] not in ACCENTS: l[k] = "blue"
    l["cursor"] = re.sub(r"[^A-Za-z0-9_.-]", "", str(l["cursor"])) or DEFAULT["cursor"]
    sp = str(l["start_icon"] or "")
    l["start_icon"] = sp if (sp and os.path.isabs(sp) and sp.lower().endswith((".png", ".svg", ".jpg", ".jpeg"))) else ""
    return l

def from_preset(key):
    return normalize(PRESETS[key]["look"]) if key in PRESETS else normalize()

# ---------------- colours ----------------
def hex_rgb(h): h = h.lstrip("#"); return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
def rgb_hex(c): return "#%02x%02x%02x" % tuple(max(0, min(255, int(round(x)))) for x in c)

def accent_pair(look):
    """(main, light) colours of the chosen accent; a custom colour gets a lighter twin made from it."""
    if look["accent"] == "custom":
        r, g, b = (x / 255 for x in hex_rgb(look["custom"])); h, l, s = colorsys.rgb_to_hls(r, g, b)
        lr, lg, lb = colorsys.hls_to_rgb(h, min(0.8, l + 0.22), s)
        return look["custom"].lower(), rgb_hex((lr * 255, lg * 255, lb * 255))
    return ACCENTS[look["accent"]]

def hue_of(hexc):
    return colorsys.rgb_to_hls(*(x / 255 for x in hex_rgb(hexc)))[0]

def shift_hex(hexc, delta):
    """Rotate the hue of one colour; lightness and saturation stay (greys and blacks are untouched)."""
    r, g, b = (x / 255 for x in hex_rgb(hexc)); h, l, s = colorsys.rgb_to_hls(r, g, b)
    nr, ng, nb = colorsys.hls_to_rgb((h + delta) % 1.0, l, s)
    return rgb_hex((nr * 255, ng * 255, nb * 255))

def accent_delta(look): return hue_of(accent_pair(look)[0]) - BLUE_HUE
def win_delta(look):
    """hue shift of the window frames: their own colour if one is set, else the accent"""
    return hue_of(look["win_accent"]) - BLUE_HUE if look.get("win_accent") else accent_delta(look)
def folder_delta(look): return hue_of(look["folder_color"]) - BLUE_HUE if look.get("folder_color") else None

# ---------------- generated files ----------------
SYS_GTK_CSS = "/usr/share/themes/LMG-Neon/gtk-3.0/gtk.css"

def _bluish(hexc):
    h, l, sa = colorsys.rgb_to_hls(*(x / 255 for x in hex_rgb(hexc)))
    return 0.45 <= h <= 0.72 and sa > 0.2 and 0.04 < l < 0.97

def recolor_css_text(text, delta):
    """Rotate the hue of every BLUE hex colour and rgb()/rgba() colour in a stylesheet: greys, whites, and the red / amber / green of warnings stay."""
    def rgba(m):
        r, g, b = (int(x) for x in (m.group(2), m.group(3), m.group(4)))
        c = "#%02x%02x%02x" % (r, g, b)
        if not _bluish(c): return m.group(0)
        nr, ng, nb = hex_rgb(shift_hex(c, delta))
        return "%s(%d,%d,%d%s)" % (m.group(1), nr, ng, nb, m.group(5) or "")
    text = re.sub(r"(rgba?)\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*((?:,\s*[\d.]+\s*)?)\)", rgba, text)
    return re.sub(r"#([0-9a-fA-F]{6})\b", lambda m: shift_hex("#" + m.group(1), delta) if _bluish("#" + m.group(1)) else m.group(0), text)

def theme_css(look):
    """The whole LMG-Neon stylesheet with the accent's hue (sidebar, bars, scroll bars, switches ... every fixed blue of the theme); "" for blue."""
    d = accent_delta(look)
    if abs(d) < 0.004: return ""
    try: t = open(SYS_GTK_CSS, encoding="utf-8").read()
    except OSError: return ""
    t = "\n".join(l for l in t.splitlines() if not l.lstrip().startswith("@import"))
    return "/* the theme in the accent's hue */\n" + recolor_css_text(t, d) + "\n"

_TINT = [None]

def tint(rgb, look=None):
    """(r, g, b) 0..1 drawn in blue by a program -> the same colour in the accent's hue (for pictures a program paints itself)."""
    try:
        if look is None:
            if _TINT[0] is None: _TINT[0] = accent_delta(load())      # read once per program
            d = _TINT[0]
        else: d = accent_delta(look)
        if abs(d) < 0.004: return tuple(rgb)
        h, l, sa = colorsys.rgb_to_hls(*rgb[:3]); return tuple(colorsys.hls_to_rgb((h + d) % 1.0, l, sa)) + tuple(rgb[3:])
    except Exception: return tuple(rgb)

def accent_css(look):
    a, b = accent_pair(look); p = look
    r = p["radius"]
    return (
        "/* generated by LMG Customize - edit in LMG Customize, not here */\n"
        "@define-color lmg_neon %s;\n@define-color lmg_cyan %s;\n@define-color lmg_aurora %s;\n"
        "@define-color theme_selected_bg_color %s;\n@define-color selected_bg_color %s;\n"
        % (a, b, b, a, a)
        + theme_css(look)
        + "scale highlight, progressbar progress, levelbar block.filled { background-image: linear-gradient(to right, %s, %s); }\n" % (a, b)
        + (".lmg-card { border-radius: %dpx; }\n" % (r + 4))
        + _shape_css(p) + _panel_css(p) + _menu_css(p) + _sidebar_css(p))

def _sidebar_css(p):
    if p["sb_opacity"] >= 100 and not p["sb_radius"] and not p["sb_color"]: return ""
    r, g, b = hex_rgb(p["sb_color"] or "#080e1c")
    return (".lmg-sidebar { background-image: none; background-color: rgba(%d,%d,%d,%.2f); border-radius: %dpx; }\n" % (r, g, b, p["sb_opacity"] / 100.0, p["sb_radius"]))

def control_radius(p):
    """Radius of every button, search box and list row in the panel and the start menu: follows the window corner radius (at most 12 px),
    so Sharp is square everywhere and the default is softly rounded everywhere, never a mix of squares and pills."""
    return max(0, min(12, p["radius"]))

def _shape_css(p):
    c = control_radius(p); pc = min(c, 8)   # inside the panel every button (start, launchers, tray, open windows) has the same modest radius: never pills
    return (".xfce4-panel button, #XfcePanelWindow button { border-radius: %dpx; }\n" % pc
            + "#whiskermenu-button, .xfce4-panel #whiskermenu-button { border-radius: %dpx; }\n" % pc
            + "#whiskermenu-window entry, #whiskermenu-window button, #whiskermenu-window treeview.view:selected, #whiskermenu-window row { border-radius: %dpx; }\n" % c
            + "levelbar block { border-radius: %dpx; }\n" % (99 if c else 0))

def _menu_css(p):
    a = accent_pair(p)[0]; mr = p["menu_radius"]
    css = "#whiskermenu-window { border-radius: %dpx; border: 1px solid alpha(%s, 0.6); }\n" % (mr, a)
    if p["menu_bg"]: css += "#whiskermenu-window, #whiskermenu-window box { background-color: %s; background-image: none; }\n" % p["menu_bg"]
    if p["menu_text"]: css += "#whiskermenu-window label, #whiskermenu-window button { color: %s; }\n" % p["menu_text"]
    css += "#whiskermenu-window treeview:selected, #whiskermenu-window row:selected, #whiskermenu-window button:checked { background-color: alpha(%s, 0.40); background-image: none; }\n" % a
    return css

def panel_radius(p):
    """One rule for every shape of the panel: the bar is square, the island and the dock follow the window corner radius (a little more), so the
    panel, the start menu and the windows look like one family."""
    if p["panel_style"] == "bar": return 0
    return min(28, p["radius"] + (4 if p["panel_style"] == "island" else 8))

def _panel_css(p):
    a = accent_pair(p)[0]
    if p["panel_style"] == "bar": return ""
    rad = panel_radius(p)
    return ("#XfcePanelWindow { border-radius: %dpx; border: 1px solid alpha(%s, 0.55); }\n"
            "" % (rad, a))

def picom_conf(look):
    l = look; r = l["radius"]
    anim = {"smooth": (0.22, 0.18, 0.24), "fast": (0.12, 0.10, 0.14)}.get(l["anim"])
    out = ["# generated by LMG Customize", 'backend = "glx";', "vsync = true;", "use-damage = false;", "unredir-if-possible = false;", "glx-no-stencil = true;",
           "fading = false;", "corner-radius = %d;" % r,
           'rounded-corners-exclude = ["window_type = \'desktop\'", "window_type = \'dock\'"];',
           "shadow = %s;" % ("true" if l["shadow"] else "false"), "shadow-radius = %d;" % l["shadow_size"], "shadow-opacity = 0.55;",
           "shadow-offset-x = %d;" % -(l["shadow_size"] // 2), "shadow-offset-y = %d;" % -(l["shadow_size"] // 2),
           'shadow-exclude = ["window_type = \'desktop\'", "class_g = \'Xfce4-screenshooter\'"];',
           "inactive-opacity = %.2f;" % (l["inactive_opacity"] / 100), "frame-opacity = 1.0;",
           'opacity-rule = ["100:class_g = \'mpv\'", "100:fullscreen"];']
    if l["blur"]:
        out += ['blur-method = "dual_kawase";', "blur-strength = %d;" % l["blur_strength"],
                'blur-background-exclude = ["window_type = \'desktop\'", "class_g = \'Xfce4-screenshooter\'"];']
    if anim:
        o, c, g = anim
        out += ["animations = (",
                '  { triggers = ["open", "show"]; preset = "appear"; duration = %.2f; scale = 0.94; },' % o,
                '  { triggers = ["close", "hide"]; preset = "disappear"; duration = %.2f; scale = 0.94; },' % c,
                '  { triggers = ["geometry"]; preset = "geometry-change"; duration = %.2f; }' % g, ");"]
    return "\n".join(out) + "\n"

def whisker_updates(look):
    return {"menu-opacity": str(look["menu_opacity"]),
            "button-icon": look["start_icon"] or (HOME + "/.config/lmg/look/logo-start.png" if os.path.exists(HOME + "/.config/lmg/look/logo-start.png") and abs(accent_delta(look)) >= 0.004 else "/usr/share/lmg/branding/logo-start.png")}

def xfconf_plan(look):
    """[(channel, property, type, value)] that LMG Customize sets. Only things that are part of the look."""
    l = look; theme = "LMG-Neon" if win_delta(l) == 0 else "LMG-Custom"
    layout = "O|HMC" if l["buttons"] == "right" else "CHM|O"
    top = l["panel_pos"] == "top"
    plan = [("xfwm4", "/general/theme", "string", theme), ("xfwm4", "/general/button_layout", "string", layout),
            ("xfwm4", "/general/title_alignment", "string", l["title_align"]),
            ("xsettings", "/Gtk/CursorThemeName", "string", l["cursor"]), ("xsettings", "/Gtk/CursorThemeSize", "int", l["cursor_size"]),
            ("xfce4-panel", "/panels/panel-1/size", "uint", l["panel_size"]),
            ("xfce4-panel", "/panels/panel-1/icon-size", "uint", max(16, l["panel_size"] - 16)),
            ("xfce4-panel", "/panels/panel-1/position", "string", "p=%d;x=0;y=0" % (8 if top else 10)),
            ("xfce4-panel", "/panels/panel-1/length", "double", 100 if l["panel_style"] == "bar" else (62 if l["panel_style"] == "island" else 46)),
            ("xfce4-panel", "/panels/panel-1/background-style", "uint", 0 if l["panel_opacity"] >= 100 and l["panel_style"] == "bar" else 1),
            ("xfce4-panel", "/panels/panel-1/background-rgba", "rgba", tuple(c / 255 for c in hex_rgb(l["panel_color"])) + (l["panel_opacity"] / 100,)),
            ("xsettings", "/Net/IconThemeName", "string", icon_theme_name(l)),
            ("xfce4-desktop", "/desktop-icons/icon-size", "uint", l["desk_icon_size"])]
    if l["font"] or l["font_size"] != 10:
        plan.append(("xsettings", "/Gtk/FontName", "string", "%s %d" % (l["font"] or "Noto Sans", l["font_size"])))
    if l["mono_font"]: plan.append(("xsettings", "/Gtk/MonospaceFontName", "string", "%s %d" % (l["mono_font"], l["font_size"])))
    if l["title_font"]: plan.append(("xfwm4", "/general/title_font", "string", l["title_font"]))
    if l["wallpaper"]:
        plan += [("xfce4-desktop", "/backdrop/screen0/monitor0/workspace0/last-image", "string", l["wallpaper"]),
                 ("xfce4-desktop", "/backdrop/screen0/monitor0/workspace0/image-style", "int", l["wallpaper_style"])]
    return plan

def icon_theme_name(look):
    """LMG-Neon follows the accent colour (as LMG-Custom) unless tinting is off; any other installed icon theme is used as it is."""
    if look["icon_theme"] == "LMG-Neon" and ((look["icon_tint"] and look["accent"] != "blue") or look["folder_color"]): return "LMG-Custom"
    return look["icon_theme"]

def installed_icon_themes():
    found = set()
    for base in ("/usr/share/icons", HOME + "/.local/share/icons", HOME + "/.icons"):
        try:
            for n in os.listdir(base):
                if n in ("hicolor", "default", "LMG-Custom", "LMG-Cursor"): continue
                if os.path.exists(os.path.join(base, n, "index.theme")) and not os.path.isdir(os.path.join(base, n, "cursors")): found.add(n)
        except Exception: pass
    return sorted(found | {"LMG-Neon"})

def tile_conf(look):
    return {"enabled": look["tiling"], "gaps_in": look["gaps_in"], "gaps_out": look["gaps_out"], "layout": look["tile_layout"], "border": look["border"]}

# ---------------- recolouring the window theme ----------------
def recolor_xpm_text(text, delta):
    """Hue-rotate every `c #RRGGBB` entry of one XPM file; the pixel data (colour codes) stays as it is."""
    return re.sub(r"(\bc\s+)(#[0-9a-fA-F]{6})\b", lambda m: m.group(1) + shift_hex(m.group(2), delta), text)

def build_xfwm_theme(look, src=SYS_THEME_XFWM, dst=None):
    dst = dst or (HOME + "/.local/share/themes/LMG-Custom/xfwm4")
    d = win_delta(look)
    shutil.rmtree(os.path.dirname(dst), ignore_errors=True); os.makedirs(dst, exist_ok=True)
    n = 0
    for f in os.listdir(src):
        sp = os.path.join(src, f)
        if f.endswith(".xpm"):
            with open(sp, encoding="latin-1") as fh: txt = fh.read()
            with open(os.path.join(dst, f), "w", encoding="latin-1") as fh: fh.write(recolor_xpm_text(txt, d))
            n += 1
        elif f == "themerc":
            with open(sp, encoding="utf-8") as fh: txt = fh.read()
            with open(os.path.join(dst, f), "w", encoding="utf-8") as fh: fh.write(recolor_svg_text(txt, d))
        elif f.endswith(".png"):
            continue          # xfwm4 loads a .png before the .xpm of the same name: a blue .png left here hides the recoloured .xpm (the frame colour never changed)
        elif os.path.isfile(sp):
            shutil.copy(sp, os.path.join(dst, f))
    return n

SYS_ICONS = "/usr/share/icons/LMG-Neon"

def recolor_svg_text(text, delta):
    return re.sub(r"#([0-9a-fA-F]{6})\b", lambda m: shift_hex("#" + m.group(1), delta), text)

def build_icon_theme(look, src=SYS_ICONS, dst=None):
    """~/.local/share/icons/LMG-Custom: the LMG-Neon icons with the accent's hue (falls back to LMG-Neon for anything else)."""
    dst = dst or (HOME + "/.local/share/icons/LMG-Custom")
    d = accent_delta(look); fd = folder_delta(look); shutil.rmtree(dst, ignore_errors=True); n = 0
    for root, _dirs, files in os.walk(src):
        rel = os.path.relpath(root, src); os.makedirs(os.path.join(dst, rel), exist_ok=True)
        for f in files:
            sp = os.path.join(root, f); tp = os.path.join(dst, rel, f)
            if f.endswith(".svg"):
                with open(sp, encoding="utf-8", errors="replace") as fh: t = fh.read()
                with open(tp, "w", encoding="utf-8") as fh: fh.write(recolor_svg_text(t, fd if (fd is not None and re.match(r"(folder|inode-directory|user-)", f)) else d))
                n += 1
            elif f == "index.theme":
                with open(sp) as fh: t = fh.read()
                t = re.sub(r"^Name=.*$", "Name=LMG-Custom", t, flags=re.M); t = re.sub(r"^Inherits=.*$", "Inherits=LMG-Neon,Adwaita,hicolor", t, flags=re.M)
                with open(tp, "w") as fh: fh.write(t)
            else: shutil.copy(sp, tp)
    return n

def recolor_png(src, dst, delta):
    """A PNG with its hue rotated (the LMG logos are blue pictures). Pure GdkPixbuf + colorsys: no other tool needed."""
    import gi; gi.require_version("GdkPixbuf", "2.0")
    from gi.repository import GdkPixbuf
    pb = GdkPixbuf.Pixbuf.new_from_file(src); n = pb.get_n_channels(); rs = pb.get_rowstride(); w, h = pb.get_width(), pb.get_height()
    px = bytearray(pb.get_pixels()); cache = {}
    for y in range(h):
        for x in range(w):
            i = y * rs + x * n; key = (px[i], px[i + 1], px[i + 2])
            v = cache.get(key)
            if v is None:
                hh, l, sa = colorsys.rgb_to_hls(key[0] / 255, key[1] / 255, key[2] / 255)
                v = cache[key] = tuple(int(round(c * 255)) for c in colorsys.hls_to_rgb((hh + delta) % 1.0, l, sa))
            px[i], px[i + 1], px[i + 2] = v
    out = GdkPixbuf.Pixbuf.new_from_bytes(GLib_bytes(bytes(px)), pb.get_colorspace(), pb.get_has_alpha(), 8, w, h, rs)
    os.makedirs(os.path.dirname(dst), exist_ok=True); out.savev(dst, "png", [], [])

def GLib_bytes(b):
    from gi.repository import GLib
    return GLib.Bytes.new(b)

BRAND_ICONS = ("lmg-start", "lmgos", "lmg-game-center")

def recolor_brand(look, home=HOME, sysdir="/usr/share"):
    """The blue LMG logos (start button, OS logo, Game Center) in the accent's hue: copies in ~/.local/share/icons/hicolor and ~/.config/lmg/look
    that win over the system ones; removed again for blue. Returns the start-button picture to use ('' = the system one)."""
    d = accent_delta(look); outs = []
    for dirpath, _dn, files in os.walk(sysdir + "/icons/hicolor"):
        for f in files:
            if f[:-4] in BRAND_ICONS and f.endswith(".png"): outs.append((os.path.join(dirpath, f), home + "/.local/share/icons/hicolor/" + os.path.relpath(dirpath, sysdir + "/icons/hicolor") + "/" + f))
    start_src = sysdir + "/lmg/branding/logo-start.png"; start_dst = home + "/.config/lmg/look/logo-start.png"
    if abs(d) < 0.004:
        for _s, t in outs + [(None, start_dst)]:
            try: os.remove(t)
            except OSError: pass
        return ""
    for s_, t in outs:
        try: recolor_png(s_, t, d)
        except Exception: pass
    try: recolor_png(start_src, start_dst, d); return start_dst
    except Exception: return ""

def apply_app_icons(look, apps_dirs=("/usr/share/applications",), home=HOME):
    """A picture of your own for an app: a copy of its launcher in ~/.local/share/applications with Icon= changed. Earlier overrides
    that are no longer wanted are removed (only files this function wrote, marked X-LMG-Customize)."""
    dst = home + "/.local/share/applications"; os.makedirs(dst, exist_ok=True); wrote = []
    for f in os.listdir(dst):
        fp = os.path.join(dst, f)
        try:
            if f.endswith(".desktop") and "X-LMG-Customize=true" in open(fp).read() and f not in look["app_icons"]: os.remove(fp)
        except Exception: pass
    for did, icon in look["app_icons"].items():
        src = next((os.path.join(d, did) for d in apps_dirs if os.path.exists(os.path.join(d, did))), None)
        if not src: continue
        lines = [l for l in open(src, encoding="utf-8", errors="replace").read().splitlines() if not l.startswith("Icon=") and not l.startswith("X-LMG-Customize")]
        out, done = [], False
        for l in lines:
            out.append(l)
            if l.strip() == "[Desktop Entry]" and not done: out += ["Icon=" + icon, "X-LMG-Customize=true"]; done = True
        with open(os.path.join(dst, did), "w") as fh: fh.write("\n".join(out) + "\n")
        wrote.append(did)
    return wrote

# ---------------- applying ----------------
def _xfconf(plan, run):
    for ch, prop, typ, val in plan:
        if typ == "rgba":
            r, g, b, a = val
            args = ["xfconf-query", "-c", ch, "-p", prop, "-n", "-t", "double", "-s", str(r), "-t", "double", "-s", str(g), "-t", "double", "-s", str(b), "-t", "double", "-s", str(a)]
            run(["xfconf-query", "-c", ch, "-p", prop, "-r"]); run(args); continue
        run(["xfconf-query", "-c", ch, "-p", prop, "-n", "-t", typ, "-s", str(val)])
        run(["xfconf-query", "-c", ch, "-p", prop, "-s", str(val)])

def patch_rc(path, updates):
    try: lines = open(path).read().splitlines()
    except Exception: lines = []
    seen = set(); out = []
    for ln in lines:
        k = ln.split("=", 1)[0]
        if k in updates: out.append("%s=%s" % (k, updates[k])); seen.add(k)
        else: out.append(ln)
    for k, v in updates.items():
        if k not in seen: out.append("%s=%s" % (k, v))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f: f.write("\n".join(out) + "\n")

def _run(cmd):
    try: return subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    except Exception: return None

def gtk4_css(look):
    """libadwaita (GTK4) programs ignore GTK themes: they take their colours from these names. Dark surfaces of LMG-Neon + the chosen accent."""
    main, light = accent_pair(look)
    return """/* LMG OS: dark colours for GTK4 / libadwaita programs (file dialogs, settings pages ...) */
@define-color accent_bg_color %s;
@define-color accent_color %s;
@define-color accent_fg_color #ffffff;
@define-color window_bg_color #060a14;
@define-color window_fg_color #e6efff;
@define-color view_bg_color #0b1222;
@define-color view_fg_color #e6efff;
@define-color headerbar_bg_color #0b1222;
@define-color headerbar_fg_color #e6efff;
@define-color headerbar_border_color #1a2c52;
@define-color card_bg_color #101a30;
@define-color card_fg_color #e6efff;
@define-color dialog_bg_color #0b1222;
@define-color dialog_fg_color #e6efff;
@define-color popover_bg_color #101a30;
@define-color popover_fg_color #e6efff;
@define-color sidebar_bg_color #0b1222;
@define-color sidebar_fg_color #e6efff;
@define-color secondary_sidebar_bg_color #060a14;
@define-color secondary_sidebar_fg_color #e6efff;
""" % (main, light)

def write_files(look, home=HOME):
    """Everything that is plain files (testable). Returns the list of written paths."""
    d = home + "/.config/lmg/look"; os.makedirs(d, exist_ok=True); w = []
    def put(path, text):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f: f.write(text)
        w.append(path)
    put(d + "/accent.css", accent_css(look))
    put(home + "/.config/gtk-3.0/gtk.css", "@import url(\"file://%s/accent.css\");\n" % d)
    put(home + "/.config/picom/picom-look.conf", picom_conf(look))
    put(home + "/.config/gtk-4.0/gtk.css", gtk4_css(look))
    put(d + "/tile.json", json.dumps(tile_conf(look), indent=1))
    put(d + "/look.json", json.dumps(look, indent=1))
    patch_rc(home + "/.config/xfce4/panel/whiskermenu-1.rc", whisker_updates(look)); w.append("whiskermenu-1.rc")
    return w

def apply(look, run=_run, restart=True):
    look = normalize(look); recolor_brand(look); write_files(look)
    if win_delta(look) != 0: build_xfwm_theme(look)
    if look["wallpaper"]:      # every monitor / workspace the desktop already has
        q = shlex.quote
        run(["sh", "-c", "for p in $(xfconf-query -c xfce4-desktop -l | grep -E 'last-image$'); do xfconf-query -c xfce4-desktop -p $p -s %s; xfconf-query -c xfce4-desktop -p ${p%%last-image}image-style -n -t int -s %d; done" % (q(look["wallpaper"]), look["wallpaper_style"])])
    if icon_theme_name(look) == "LMG-Custom": build_icon_theme(look); run(["gtk-update-icon-cache", "-f", "-t", HOME + "/.local/share/icons/LMG-Custom"])
    apply_app_icons(look)
    plan = xfconf_plan(look)
    # running programs keep the old pictures when the icon theme is rebuilt under the same name: switch away and back so every GTK program reloads
    run(["xfconf-query", "-c", "xsettings", "-p", "/Net/IconThemeName", "-n", "-t", "string", "-s", "hicolor"]); time.sleep(0.4)
    # same for the window frames: xfwm4 reloads its theme only when the theme NAME changes, so a new colour under the same name (LMG-Custom) was never shown
    if win_delta(look) != 0:
        run(["xfconf-query", "-c", "xfwm4", "-p", "/general/theme", "-n", "-t", "string", "-s", "LMG-Neon"]); time.sleep(0.5)
    _xfconf(plan, run)
    if restart:
        run(["xfce4-panel", "-r"]); run(["sh", "-c", "lmg-session-apply >/dev/null 2>&1 &"])
        run(["sh", "-c", "pkill -f 'lmg/desktop_layer.py'; sleep 1; setsid lmg-desktop-layer >/dev/null 2>&1 &"])     # its folders are painted in the accent's hue
        run(["sh", "-c", "pkill -f 'lmg-sidebar'; setsid lmg-sidebar >/dev/null 2>&1 &"])      # re-reads the colours / shape of the sidebar
        run(["sh", "-c", "pkill -f 'lmg-tile daemon'; " + ("setsid lmg-tile daemon >/dev/null 2>&1 &" if look["tiling"] else "true")])
    return look

def load_current(home=HOME):
    try: return normalize(json.load(open(home + "/.config/lmg/look/look.json")))
    except Exception: return normalize()
