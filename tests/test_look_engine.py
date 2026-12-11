#!/usr/bin/python3
import json, os, re, sys, tempfile
LIB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "config/includes.chroot_after_packages/usr/lib/lmg")
sys.path.insert(0, LIB)
import look_engine as E, lmg_tile as T

n = E.normalize({"radius": 999, "accent": "nope", "panel_style": "x", "custom": "red", "cursor": "../../etc", "start_icon": "relative.png", "gaps_in": -5})
assert n["radius"] == 24 and n["accent"] == "blue" and n["panel_style"] == "bar" and n["custom"] == "#2d8cff" and n["gaps_in"] == 0
assert "/" not in n["cursor"] and n["start_icon"] == "", n
assert E.normalize({"start_icon": "/home/u/logo.PNG"})["start_icon"] == "/home/u/logo.PNG"
assert E.normalize()["accent"] == "blue" and E.accent_delta(E.normalize()) == 0
for k in E.PRESETS: E.from_preset(k)
# the product name is not a look setting at all
assert "name" not in E.DEFAULT and E.PROTECTED_NAME == "LMG OS"
# colours
g = E.normalize({"accent": "green"}); a, b = E.accent_pair(g); assert a == "#22d36b"
assert abs(E.hue_of(E.shift_hex("#2d8cff", E.accent_delta(g))) - E.hue_of("#22d36b")) < 0.02
assert E.shift_hex("#101010", 0.3) == "#101010" and E.shift_hex("#ffffff", 0.3) == "#ffffff"
c = E.accent_pair(E.normalize({"accent": "custom", "custom": "#aa3300"})); assert c[0] == "#aa3300" and c[1] != c[0]
css = E.accent_css(g); assert "@define-color lmg_neon #22d36b;" in css and css.count("{") == css.count("}")
# picom config: balanced, only known keys
pc = E.picom_conf(E.normalize({"blur": True, "radius": 14, "anim": "fast"}))
assert "corner-radius = 14;" in pc and "dual_kawase" in pc and pc.count("(") == pc.count(")") and pc.count("[") == pc.count("]")
assert "animations" not in E.picom_conf(E.normalize({"anim": "off"})) and "dual_kawase" not in E.picom_conf(E.normalize())
# xpm recolour only touches colour entries
x = '"AA c #2d8cff",\n"BB c None",\n"CC c #ffffff",\n"xxAA"'
r = E.recolor_xpm_text(x, 0.2); assert "None" in r and "#ffffff" in r and "#2d8cff" not in r and '"xxAA"' in r
# files
with tempfile.TemporaryDirectory() as h:
    rc = h + "/.config/xfce4/panel/whiskermenu-1.rc"; os.makedirs(os.path.dirname(rc)); open(rc, "w").write("favorites=a.desktop\nmenu-opacity=96\nbutton-icon=/x.png\n")
    w = E.write_files(E.normalize({"accent": "purple", "menu_opacity": 70, "start_icon": "/home/u/my.png"}), home=h)
    assert os.path.exists(h + "/.config/lmg/look/accent.css") and os.path.exists(h + "/.config/picom/picom-look.conf")
    rct = open(rc).read(); assert "favorites=a.desktop" in rct and "menu-opacity=70" in rct and "button-icon=/home/u/my.png" in rct and rct.count("menu-opacity") == 1
    assert json.load(open(h + "/.config/lmg/look/look.json"))["accent"] == "purple"
    assert "accent.css" in open(h + "/.config/gtk-3.0/gtk.css").read()
    assert E.load_current(home=h)["menu_opacity"] == 70
    src = h + "/src"; os.makedirs(src); open(src + "/a.xpm", "w").write(x); open(src + "/themerc", "w").write("x=1")
    assert E.build_xfwm_theme(E.normalize({"accent": "red"}), src=src, dst=h + "/dst/xfwm4") == 1 and os.path.exists(h + "/dst/xfwm4/themerc")
# the system theme really recolours (no broken XPM)
SYS = os.path.join(LIB, "..", "..", "share/themes/LMG-Neon/xfwm4")
if os.path.isdir(SYS):
    with tempfile.TemporaryDirectory() as h:
        cnt = E.build_xfwm_theme(E.normalize({"accent": "orange"}), src=SYS, dst=h + "/x")
        assert cnt > 20; t = open(h + "/x/" + next(f for f in os.listdir(h + "/x") if f.endswith(".xpm")), encoding="latin-1").read(); assert t.startswith("/* XPM */")
# plan
plan = E.xfconf_plan(E.normalize({"panel_pos": "top", "buttons": "left", "accent": "red"}))
d = {p: v for _c, p, _t, v in plan}; assert d["/panels/panel-1/position"] == "p=8;x=0;y=0" and d["/general/theme"] == "LMG-Custom" and d["/general/button_layout"] == "CHM|O"
assert {p: v for _c, p, _t, v in E.xfconf_plan(E.normalize())}["/general/theme"] == "LMG-Neon"
# boot variants shipped for every accent but blue, and the name stays LMG OS
TH = os.path.join(LIB, "..", "..", "share/plymouth/themes")
for k in E.ACCENTS:
    t = "lmg" if k == "blue" else "lmg-" + k
    p = open("%s/%s/%s.plymouth" % (TH, t, t)).read(); assert "Name=LMG OS" in p and "/themes/%s\n" % t in p + "\n", t
    assert os.path.exists("%s/%s/sd-77.png" % (TH, t)) and os.path.exists("%s/%s/lmg.script" % (TH, t))
# helper only accepts the fixed list
hp = open(os.path.join(LIB, "bin/lmg-helper")).read()
assert 'GRUB_DISTRIBUTOR=\\"LMG OS\\"' in hp or "GRUB_DISTRIBUTOR=\"LMG OS\"" in hp or 'GRUB_DISTRIBUTOR="LMG OS"' in hp
# tiling layout: inside the area, no overlap, gaps respected
for kind in ("dwindle", "columns", "rows"):
    for n in range(1, 9):
        rs = T.layout(n, (0, 30, 1920, 1010), kind, 6, 10); assert len(rs) == n
        for (x, y, w, h) in rs: assert x >= 10 and y >= 40 and x + w <= 1910 and y + h <= 1030 and w > 50 and h > 50, (kind, n, rs)
        for i in range(n):
            for j in range(i + 1, n):
                a, b = rs[i], rs[j]; assert a[0] + a[2] <= b[0] or b[0] + b[2] <= a[0] or a[1] + a[3] <= b[1] or b[1] + b[3] <= a[1], (kind, n, a, b)
assert T.layout(0, (0, 0, 100, 100)) == []
assert T.neighbour(T.layout(2, (0, 0, 1000, 600)), 0, "R") == 1 and T.neighbour(T.layout(2, (0, 0, 1000, 600)), 0, "L") is None

# dynamic tiling tree: random open / close / swap / resize keeps a valid layout
import random, tile_tree as TT
random.seed(7); area = (0, 30, 1920, 1010); gp = 6
for rnd in range(40):
    root = None; live = []
    for step in range(60):
        op = random.random()
        if op < 0.55 or len(live) < 2:
            w = "w%d_%d" % (rnd, step); root = TT.insert(root, w, random.choice(live) if live and random.random() < 0.8 else None, area, gp); live.append(w)
        elif op < 0.8:
            w = random.choice(live); live.remove(w); root = TT.remove(root, w)
        elif op < 0.9: TT.swap(root, *random.sample(live, 2))
        else: TT.move_divider(root, random.choice(live), random.choice("LRUD"), random.choice((0.05, 0.3)))
        assert sorted(TT.leaves(root)) == sorted(live)
        rs = TT.rects(root, area, gp)
        for w, (x, y, ww, hh) in rs.items(): assert x >= 0 and y >= 30 and x + ww <= 1920 and y + hh <= 1040 and ww > 0 and hh > 0, (w, rs[w])
        ids = list(rs)
        for i in range(len(ids)):
            for j in range(i + 1, len(ids)):
                a, b = rs[ids[i]], rs[ids[j]]; assert a[0] + a[2] <= b[0] or b[0] + b[2] <= a[0] or a[1] + a[3] <= b[1] or b[1] + b[3] <= a[1]
# closing the middle window gives its room to the neighbour; a dragged edge changes the ratio
r2 = None
for w in "abc": r2 = TT.insert(r2, w, "a" if w == "b" else "b", (0, 0, 1000, 600), 6)
r2 = TT.remove(r2, "b"); assert set(TT.rects(r2, (0, 0, 1000, 600), 6)) == {"a", "c"}
r3 = TT.insert(TT.insert(None, "a", None, (0, 0, 1000, 600), 6), "b", "a", (0, 0, 1000, 600), 6)
assert TT.fit_ratio(r3, "a", (0, 0, 1000, 600), 6, (0, 0, 700, 600)) and abs(TT.rects(r3, (0, 0, 1000, 600), 6)["a"][2] - 700) < 3
assert TT.window_at(TT.rects(r3, (0, 0, 1000, 600), 6), 900, 100) == "b"
# icons, menu colours
im = E.normalize({"menu_bg": "blue", "menu_text": "#112233", "icon_theme": "../x", "app_icons": {"a.desktop": "/p/x.png", "../b.desktop": "/p/y.png", "c.desktop": "rel.png"}})
assert im["menu_bg"] == "" and im["menu_text"] == "#112233" and im["app_icons"] == {"a.desktop": "/p/x.png"} and "/" not in im["icon_theme"]
assert E.icon_theme_name(E.normalize()) == "LMG-Neon" and E.icon_theme_name(E.normalize({"accent": "red"})) == "LMG-Custom" and E.icon_theme_name(E.normalize({"accent": "red", "icon_tint": False})) == "LMG-Neon"
assert E.icon_theme_name(E.normalize({"icon_theme": "Adwaita", "accent": "red"})) == "Adwaita"
mc = E.accent_css(E.normalize({"menu_bg": "#101820", "menu_radius": 9})); assert "#whiskermenu-window" in mc and "#101820" in mc and "border-radius: 9px" in mc and mc.count("{") == mc.count("}")
assert E.recolor_svg_text('<stop stop-color="#00e5ff"/><path fill="none"/>', 0.3).count("#") == 1
with tempfile.TemporaryDirectory() as h:
    ap = h + "/apps"; os.makedirs(ap); open(ap + "/a.desktop", "w").write("[Desktop Entry]\nName=A\nIcon=old\nExec=a\n")
    lk = E.normalize({"app_icons": {"a.desktop": "/p/x.png"}}); assert E.apply_app_icons(lk, apps_dirs=(ap,), home=h) == ["a.desktop"]
    t = open(h + "/.local/share/applications/a.desktop").read(); assert "Icon=/p/x.png" in t and "Icon=old" not in t and "Exec=a" in t and "X-LMG-Customize=true" in t
    E.apply_app_icons(E.normalize(), apps_dirs=(ap,), home=h); assert not os.path.exists(h + "/.local/share/applications/a.desktop")
    ICON = os.path.join(LIB, "..", "..", "share/icons/LMG-Neon")
    if os.path.isdir(ICON): assert E.build_icon_theme(E.normalize({"accent": "green"}), src=ICON, dst=h + "/ic") > 10 and "Name=LMG-Custom" in open(h + "/ic/index.theme").read()
# shutdown hold script is valid shell
import subprocess; assert subprocess.run(["sh", "-n", os.path.join(LIB, "bin/lmg-shutdown-hold")]).returncode == 0
print("look ok")

# ---- new in 2.1: window colour, folders, fonts, wallpaper, desktop icons, sidebar look
n = E.normalize({"win_accent": "#ff0000", "folder_color": "bad", "font": "Fira Sans;rm -rf", "font_size": 99, "wallpaper": "rel.png", "desk_icon_size": 5, "sb_opacity": 10, "sb_radius": 99, "sb_color": "#123456"})
assert n["win_accent"] == "#ff0000" and n["folder_color"] == "" and ";" not in n["font"] and n["font_size"] == 18 and n["wallpaper"] == "" and n["desk_icon_size"] == 32 and n["sb_opacity"] == 40 and n["sb_radius"] == 28, n
assert E.win_delta(E.normalize()) == 0 and E.win_delta(E.normalize({"win_accent": "#ff0000"})) != 0
d = E.normalize({"win_accent": "#22d36b", "font": "Fira Sans", "font_size": 12, "mono_font": "Fira Code", "title_font": "Fira Sans Bold 11", "wallpaper": "/home/u/w.jpg", "wallpaper_style": 4, "desk_icon_size": 64, "folder_color": "#ff8a2b"})
plan = {(c, p): v for c, p, t, v in E.xfconf_plan(d)}
assert plan[("xfwm4", "/general/theme")] == "LMG-Custom" and plan[("xsettings", "/Gtk/FontName")] == "Fira Sans 12" and plan[("xsettings", "/Gtk/MonospaceFontName")] == "Fira Code 12"
assert plan[("xfwm4", "/general/title_font")] == "Fira Sans Bold 11" and plan[("xfce4-desktop", "/desktop-icons/icon-size")] == 64 and plan[("xfce4-desktop", "/backdrop/screen0/monitor0/workspace0/last-image")] == "/home/u/w.jpg"
assert E.icon_theme_name(d) == "LMG-Custom"
assert ".lmg-sidebar" not in E.accent_css(E.normalize()) and "border-radius: 20px" in E.accent_css(E.normalize({"sb_radius": 20, "sb_opacity": 80}))
cs = E.accent_css(d); assert cs.count("{") == cs.count("}")
print("look ok 2.1")

# ---- the whole theme follows the accent
import tempfile
sunset = E.normalize({"accent": "custom", "custom": "#ff7a1a"})
css = E.accent_css(sunset)
assert "/* the theme in the accent's hue */" in css and "#1e90ff" not in css.lower() and "#1a62e0" not in css.lower(), "blue left in the generated theme"
assert E.accent_css(E.normalize()).count("the theme in the accent") == 0
assert E.recolor_css_text("a { color: rgba(45,140,255,0.7); background: #1e90ff; border: 1px solid #ffffff; c: #ffb86b; }", 0.5).count("#ffb86b") == 1 and "#1e90ff" not in E.recolor_css_text("#1e90ff", 0.5)
t = E.tint((0.15, 0.72, 1.0), sunset); assert t[0] > t[2], t          # blue -> orange-ish
print("theme recolor ok")

# ---- PNG logos follow the accent
try:
    import gi; gi.require_version("GdkPixbuf", "2.0")
    from gi.repository import GdkPixbuf
except Exception:
    GdkPixbuf = None
if GdkPixbuf is not None:
    import tempfile, os as _os
    h = tempfile.mkdtemp(); sysd = h + "/usr"; _os.makedirs(sysd + "/icons/hicolor/48x48/apps"); _os.makedirs(sysd + "/lmg/branding")
    pb = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, True, 8, 8, 8); pb.fill(0x1e90ffff)
    for f in (sysd + "/icons/hicolor/48x48/apps/lmg-start.png", sysd + "/lmg/branding/logo-start.png"): pb.savev(f, "png", [], [])
    r = E.recolor_brand(sunset, home=h, sysdir=sysd)
    assert r.endswith("logo-start.png") and _os.path.exists(h + "/.local/share/icons/hicolor/48x48/apps/lmg-start.png")
    o = GdkPixbuf.Pixbuf.new_from_file(r).get_pixels()[:3]; assert o[0] > o[2], list(o)
    assert E.recolor_brand(E.normalize(), home=h, sysdir=sysd) == "" and not _os.path.exists(r)
    print("png recolor ok")
