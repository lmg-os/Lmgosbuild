"""LMG-Neon window frame (xfwm4), drawn from scratch: dark glass title bar, thin electric-blue edge when active, flat glyph buttons."""
import math, os, sys
from PIL import Image, ImageDraw
OUT = sys.argv[1] if len(sys.argv) > 1 else "theme"
os.makedirs(OUT, exist_ok=True)
SS = 4
TH, BW, R = 29, 5, 8                      # title height, side border, corner radius
def hexc(h): h = h.lstrip("#"); return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
def mix(a, b, t): return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))
ST = {
    "active":   dict(top=hexc("#16264a"), bot=hexc("#0d1830"), body=hexc("#0d1830"), edge=hexc("#2f78e6"), hi=0.12, glyph=hexc("#b4c6ea")),
    "inactive": dict(top=hexc("#0f192e"), bot=hexc("#0a1224"), body=hexc("#0a1224"), edge=hexc("#1c2c4d"), hi=0.05, glyph=hexc("#5d7096")),
}
def grad(st, y):                          # colour of the title bar at row y
    return mix(st["top"], st["bot"], y / (TH - 1))
def shape_img(w, h, corners, st, kind):
    """kind: 'title' (row based gradient) or 'body'. corners: set of 'tl','tr','bl','br' rounded with radius R. Edge = outline on outer sides listed in sides."""
    raise NotImplementedError

def draw_piece(w, h, st, *, sides, corner=None, title=False, row_offset=0):
    """Pixel by pixel: outer outline on `sides` ('l','r','t','b'), optional rounded `corner` ('tl'...). title=True colours by title gradient rows."""
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); px = im.load()
    for y in range(h):
        for x in range(w):
            acc = [0.0, 0.0, 0.0, 0.0]; cov = 0; edge = 0
            for sy in range(SS):
                for sx in range(SS):
                    fx = x + (sx + .5) / SS; fy = y + (sy + .5) / SS
                    inside = True; ring = False
                    if corner:
                        # corner circle centre
                        cx = R if "l" in corner[1] else w - R; cy = R if corner[0] == "t" else h - R
                        inx = (fx < R) if "l" in corner[1] else (fx > w - R)
                        iny = (fy < R) if corner[0] == "t" else (fy > h - R)
                        if inx and iny:
                            d = math.hypot(fx - cx, fy - cy)
                            if d > R + 0.35: inside = False
                            elif d > R - 0.8: ring = True
                    if not inside: continue
                    cov += 1
                    e = ring or ("l" in sides and fx < 1.0) or ("r" in sides and fx > w - 1.0) or ("t" in sides and fy < 1.0) or ("b" in sides and fy > h - 1.0)
                    edge += 1 if e else 0
            if cov < SS * SS * 0.5: continue
            yy = y + row_offset
            base = grad(st, min(max(yy, 0), TH - 1)) if title else st["body"]
            if title and yy == 1 and "t" in sides: base = mix(base, (255, 255, 255), st["hi"])          # glass highlight under the edge
            if title and yy == TH - 1: base = mix(base, (4, 8, 18), 0.55)                              # soft separator under the bar
            t = edge / cov
            px[x, y] = mix(base, st["edge"], t) + (255,)
    return im
def glyph_on(im, name, st, state, bg_fn):
    """buttons: 21 x 29, glyph centred at (10, 14)"""
    w, h = im.size; big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0)); d = ImageDraw.Draw(big)
    cx, cy = w / 2 * SS, 14.5 * SS
    fg = st["glyph"]; lw = int(1.6 * SS)
    if state in ("prelight", "pressed"):
        red = name == "close"
        fill = (hexc("#e5484d") if red else hexc("#2f78e6")); fill = mix(fill, (0, 0, 0), 0.25) if state == "pressed" else fill
        r = 8.5 * SS; d.rounded_rectangle([cx - r, cy - r, cx + r, cy + r], radius=4 * SS, fill=fill + (255,)); fg = (255, 255, 255)
    s = 4.2 * SS
    base = name.replace("-toggled", "")
    if base == "close":
        d.line([cx - s, cy - s, cx + s, cy + s], fill=fg + (255,), width=lw); d.line([cx - s, cy + s, cx + s, cy - s], fill=fg + (255,), width=lw)
    elif base == "maximize" and "-toggled" not in name:
        d.rectangle([cx - s, cy - s, cx + s, cy + s], outline=fg + (255,), width=lw)
    elif base == "maximize":
        d.rectangle([cx - s + 1.5 * SS, cy - s - 0.5 * SS, cx + s + 0.5 * SS, cy + s - 1.5 * SS], outline=fg + (255,), width=lw)
        d.rectangle([cx - s - 0.5 * SS, cy - s + 1.5 * SS, cx + s - 1.5 * SS, cy + s + 0.5 * SS], outline=fg + (255,), width=lw, fill=None)
    elif base == "hide":
        d.line([cx - s, cy + s - SS, cx + s, cy + s - SS], fill=fg + (255,), width=lw)
    elif base == "shade":
        d.line([cx - s, cy + s * .5, cx, cy - s * .5, cx + s, cy + s * .5], fill=fg + (255,), width=lw)
    elif base == "stick":
        d.ellipse([cx - s * .6, cy - s * .6, cx + s * .6, cy + s * .6], outline=fg + (255,) if "-toggled" not in name else None, fill=fg + (255,) if "-toggled" in name else None, width=lw)
    g = big.resize((w, h), Image.LANCZOS); im.alpha_composite(g)
def button(name, state, st, w=21):
    im = Image.new("RGBA", (w, TH)); px = im.load()
    for y in range(TH):
        c = grad(st, y)
        if y == 1: c = mix(c, (255, 255, 255), st["hi"])
        if y == 0: c = st["edge"]                                  # the top edge of the frame runs under the buttons too
        if y == TH - 1: c = mix(c, (4, 8, 18), 0.55)
        for x in range(w): px[x, y] = c + (255,)
    if name != "menu": glyph_on(im, name, st, state, None)
    elif state in ("prelight", "pressed"):
        d = ImageDraw.Draw(im); d.rounded_rectangle([2, 6, w - 3, 23], radius=4, fill=(mix(st["bot"], (255, 255, 255), 0.14 if state == "prelight" else 0.07)) + (255,))
    return im
AL = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"   # safe XPM colour codes (a quote or backslash would break the file)
def save(im, name):
    im.save(os.path.join(OUT, name + ".png"))
    # xpm for old loaders (1-bit transparency)
    w, h = im.size; px = im.load(); cols = {}; rows = []
    for y in range(h):
        r = ""
        for x in range(w):
            p = px[x, y]
            if p[3] < 128: key = None
            else: key = p[:3]
            if key not in cols: n = len(cols); cols[key] = AL[n % 62] + AL[(n // 62) % 62]
            r += cols[key]
        rows.append(r)
    with open(os.path.join(OUT, name + ".xpm"), "w") as f:
        f.write("/* XPM */\nstatic char * lmg_xpm[] = {\n\"%d %d %d 2\",\n" % (w, h, len(cols)))
        for k, v in cols.items(): f.write('"%s c %s",\n' % (v, "None" if k is None else "#%02x%02x%02x" % k))
        f.write(",\n".join('"%s"' % r for r in rows) + "\n};\n")
for sname, st in ST.items():
    # title pieces (all the same tile, they only differ in what lies on top of them)
    for i in range(1, 6): save(draw_piece(8, TH, st, sides="t", title=True), "title-%d-%s" % (i, sname))
    save(draw_piece(8, TH, st, sides="tl", corner="tl", title=True), "top-left-" + sname)
    save(draw_piece(8, TH, st, sides="tr", corner="tr", title=True), "top-right-" + sname)
    save(draw_piece(BW, 24, st, sides="l"), "left-" + sname)
    save(draw_piece(BW, 24, st, sides="r"), "right-" + sname)
    save(draw_piece(24, BW, st, sides="b"), "bottom-" + sname)
    save(draw_piece(16, 16, st, sides="bl", corner="bl"), "bottom-left-" + sname)
    save(draw_piece(16, 16, st, sides="br", corner="br"), "bottom-right-" + sname)
    for n in ("close", "hide", "maximize", "maximize-toggled", "shade", "shade-toggled", "stick", "stick-toggled", "menu"):
        save(button(n, "active" if sname == "active" else "inactive", ST[sname], 22 if n == "menu" else 21), "%s-%s" % (n, sname))
for n in ("close", "hide", "maximize", "maximize-toggled", "shade", "shade-toggled", "stick", "stick-toggled", "menu"):
    for state in ("prelight", "pressed"):
        save(button(n, state, ST["active"], 22 if n == "menu" else 21), "%s-%s" % (n, state))
open(os.path.join(OUT, "themerc"), "w").write("""active_text_color=#e6efff
active_text_shadow_color=#0d1830
inactive_text_color=#6f83a8
inactive_text_shadow_color=#0a1224
button_offset=3
button_spacing=1
full_width_title=true
frame_border_top=1
maximized_offset=0
show_app_icon=true
shadow_delta_height=4
shadow_delta_width=-6
shadow_delta_x=-6
shadow_delta_y=-8
shadow_opacity=45
title_horizontal_offset=2
title_shadow_active=false
title_shadow_inactive=false
title_vertical_offset_active=0
title_vertical_offset_inactive=0
""")
print(len(os.listdir(OUT)), "files")
