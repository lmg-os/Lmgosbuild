#!/usr/bin/python3.12
"""LMG OS boot animation, drawn with cairo. frame(cr, W, H, t) paints one frame of the 'cinematic' boot (spark -> hexagon draws itself -> logo
shock-wave -> title -> breathing logo with orbiting light + loading bar). usage: boot_anim.py preview OUT.mp4 [seconds]"""
import math, os, random, subprocess, sys, tempfile, cairo
LOGO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "config", "includes.chroot_after_packages", "usr", "share", "lmg", "branding", "logo-main.png")
ACC = (0.15, 0.62, 1.0); ACC2 = (0.55, 0.35, 1.0)
_logo = None; _stars = None

def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def eo(x): return 1 - (1 - clamp(x)) ** 3
def eob(x):
    x = clamp(x); c1 = 1.5; x -= 1; return 1 + (c1 + 1) * x ** 3 + c1 * x ** 2

def hexpath(cr, cx, cy, r):
    for i in range(6):
        a = math.pi / 6 + i * math.pi / 3 + math.pi / 6 * 0
        x, y = cx + r * math.cos(a - math.pi / 2 + math.pi / 6), cy + r * math.sin(a - math.pi / 2 + math.pi / 6)
        (cr.move_to if i == 0 else cr.line_to)(x, y)
    cr.close_path()

def hex_point(cx, cy, r, u):
    """point at fraction u (0..1) of the hexagon's outline"""
    pts = [(cx + r * math.cos(math.pi / 3 * i - math.pi / 2), cy + r * math.sin(math.pi / 3 * i - math.pi / 2)) for i in range(7)]
    k = u * 6; i = min(5, int(k)); f = k - i
    return pts[i][0] + (pts[i + 1][0] - pts[i][0]) * f, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * f

def frame(cr, W, H, t, loading=True):
    global _logo, _stars
    if _logo is None: _logo = cairo.ImageSurface.create_from_png(LOGO)
    if _stars is None:
        rnd = random.Random(7); _stars = [(rnd.random(), rnd.random(), rnd.random() * 0.8 + 0.2, rnd.random() * 6.28, rnd.random() * 0.03 + 0.01) for _ in range(90)]
    cx, cy = W / 2, H / 2 - H * 0.04; S = min(W, H); R = S * 0.20
    # background: deep space, slow aurora blobs
    g = cairo.RadialGradient(cx, cy, 0, cx, cy, S * 0.9); g.add_color_stop_rgb(0, 0.03, 0.05, 0.12); g.add_color_stop_rgb(1, 0.0, 0.0, 0.02); cr.set_source(g); cr.paint()
    for k, (col, ph) in enumerate(((ACC, 0.0), (ACC2, 2.1))):
        bx = cx + math.sin(t * 0.35 + ph) * S * 0.28; by = cy + math.cos(t * 0.28 + ph) * S * 0.16
        gg = cairo.RadialGradient(bx, by, 0, bx, by, S * 0.55); gg.add_color_stop_rgba(0, *col, 0.10 * clamp(t / 1.5)); gg.add_color_stop_rgba(1, *col, 0); cr.set_source(gg); cr.paint()
    for x, y, b, ph, sp in _stars:                                  # stars drifting upward, twinkling
        yy = (y - t * sp) % 1.0; a = (0.25 + 0.5 * math.sin(t * 2 + ph) ** 2) * b * clamp(t / 0.8)
        cr.set_source_rgba(0.7, 0.85, 1, a); cr.arc(x * W, yy * H, 0.8 + b, 0, 6.2832); cr.fill()
    # 0..1.1 spark grows, hexagon outline draws itself with a bright head
    if t < 2.4:
        sp = eo(t / 0.5) * (1 - clamp((t - 0.5) / 0.4))
        if sp > 0:
            gg = cairo.RadialGradient(cx, cy, 0, cx, cy, 70 * sp + 4); gg.add_color_stop_rgba(0, 1, 1, 1, 0.9 * sp); gg.add_color_stop_rgba(0.3, *ACC, 0.6 * sp); gg.add_color_stop_rgba(1, *ACC, 0); cr.set_source(gg); cr.paint()
    u = clamp((t - 0.35) / 1.0)
    if 0 < u < 1.0 or (u >= 1 and t < 2.0):
        cr.save(); cr.set_line_join(cairo.LINE_JOIN_ROUND); cr.set_line_cap(cairo.LINE_CAP_ROUND)
        fade = 1 - clamp((t - 1.5) / 0.5)
        n = 60
        for i in range(n):                                                    # the traced outline, glowing
            a0 = (i / n) * eo(u); a1 = ((i + 1) / n) * eo(u)
            if a1 <= a0: continue
            x0, y0 = hex_point(cx, cy, R * 0.96, a0); x1, y1 = hex_point(cx, cy, R * 0.96, a1)
            for wdt, al in ((14, .10), (8, .22), (3, 0.95)):
                cr.set_line_width(wdt); cr.set_source_rgba(*ACC, al * fade * (0.4 + 0.6 * i / n)); cr.move_to(x0, y0); cr.line_to(x1, y1); cr.stroke()
        hx, hy = hex_point(cx, cy, R * 0.96, eo(u) % 1.0)
        gg = cairo.RadialGradient(hx, hy, 0, hx, hy, 26); gg.add_color_stop_rgba(0, 1, 1, 1, 0.95 * fade); gg.add_color_stop_rgba(1, *ACC, 0); cr.set_source(gg); cr.arc(hx, hy, 26, 0, 6.2832); cr.fill(); cr.restore()
    # 1.2..: the logo arrives with a shock-wave and a flash
    L = clamp((t - 1.25) / 0.7)
    if L > 0:
        flash = clamp(1 - (t - 1.25) / 0.5)
        if flash > 0:
            gg = cairo.RadialGradient(cx, cy, 0, cx, cy, S * 0.6); gg.add_color_stop_rgba(0, 1, 1, 1, 0.55 * flash); gg.add_color_stop_rgba(0.4, *ACC, 0.25 * flash); gg.add_color_stop_rgba(1, *ACC, 0); cr.set_source(gg); cr.paint()
        for wv in (0, 0.18):
            k = clamp((t - 1.25 - wv) / 1.1)
            if 0 < k < 1:
                cr.set_source_rgba(*ACC, 0.7 * (1 - k)); cr.set_line_width(3 * (1 - k) + 1); cr.arc(cx, cy, R * (0.9 + 3.2 * eo(k)), 0, 6.2832); cr.stroke()
        # breathing halo behind the logo
        br = 0.5 + 0.5 * math.sin(t * 2.2)
        gg = cairo.RadialGradient(cx, cy, R * 0.6, cx, cy, R * 2.0); gg.add_color_stop_rgba(0, *ACC, (0.22 + 0.12 * br) * L); gg.add_color_stop_rgba(1, *ACC, 0); cr.set_source(gg); cr.paint()
        sc = (0.55 + 0.45 * eob(L)) * (1 + 0.012 * math.sin(t * 2.2)); lw = _logo.get_width()
        cr.save(); cr.translate(cx, cy); cr.scale(2 * R * 1.12 / lw * sc, 2 * R * 1.12 / lw * sc); cr.translate(-lw / 2, -lw / 2); cr.set_source_surface(_logo, 0, 0); cr.paint_with_alpha(clamp(L * 1.4)); cr.restore()
        # a light sweep over the logo every ~3 s
        ph = ((t - 2.2) % 3.0) / 1.0
        if t > 2.2 and ph < 1:
            cr.save(); x = cx - R * 1.4 + R * 2.8 * ph; cr.rectangle(cx - R * 1.2, cy - R * 1.2, R * 2.4, R * 2.4); cr.clip()
            gg = cairo.LinearGradient(x - R * .25, cy - R * .25, x + R * .25, cy + R * .25); gg.add_color_stop_rgba(0, 1, 1, 1, 0); gg.add_color_stop_rgba(.5, 1, 1, 1, 0.28); gg.add_color_stop_rgba(1, 1, 1, 1, 0)
            cr.set_source(gg); cr.paint(); cr.restore()
        # orbiting light around the hexagon
        if t > 1.9:
            for j, off in enumerate((0, 0.5)):
                ux = ((t * 0.28) + off) % 1.0; ox, oy = hex_point(cx, cy, R * 1.12, ux)
                gg = cairo.RadialGradient(ox, oy, 0, ox, oy, 16); gg.add_color_stop_rgba(0, 1, 1, 1, 0.9 * clamp((t - 1.9) / 0.5)); gg.add_color_stop_rgba(1, *(ACC if j == 0 else ACC2), 0)
                cr.set_source(gg); cr.arc(ox, oy, 16, 0, 6.2832); cr.fill()
    # title appears letter by letter with a travelling highlight, then the tagline
    cr.select_font_face("sans-serif", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    fs = S * 0.062; cr.set_font_size(fs); title = "L M G   O S"; ty = cy + R * 1.12 + S * 0.12
    te = cr.text_extents(title); n = int(clamp((t - 2.0) / 0.9) * len(title) + 0.001)
    if n:
        sub = title[:n]; cr.move_to(cx - te.width / 2, ty)
        cr.set_source_rgba(*ACC, 0.30); cr.show_text(sub); cr.move_to(cx - te.width / 2 - 1, ty - 1); cr.set_source_rgba(0.92, 0.96, 1, 0.98); cr.show_text(sub)
    if t > 2.7:
        cr.set_font_size(fs * 0.34); tag = "LOGIC  MIND  GRID"; te2 = cr.text_extents(tag); a = clamp((t - 2.7) / 0.6)
        cr.set_source_rgba(0.55, 0.78, 1, 0.8 * a); cr.move_to(cx - te2.width / 2, ty + fs * 0.9); cr.show_text(tag)
    # slim loading bar with a running highlight (shown while the system loads)
    if loading and t > 2.4:
        bw, bh = S * 0.42, 5; bx, by = cx - bw / 2, ty + fs * 1.6; a = clamp((t - 2.4) / 0.5)
        cr.set_source_rgba(1, 1, 1, 0.10 * a); cr.new_sub_path(); cr.arc(bx + bh / 2, by + bh / 2, bh / 2, math.pi / 2, 1.5 * math.pi); cr.arc(bx + bw - bh / 2, by + bh / 2, bh / 2, -math.pi / 2, math.pi / 2); cr.close_path(); cr.fill()
        pos = ((t - 2.4) * 0.55) % 1.4 - 0.2; x0 = bx + bw * clamp(pos - 0.2, 0, 1); x1 = bx + bw * clamp(pos + 0.2, 0, 1)
        if x1 > x0:
            gg = cairo.LinearGradient(x0, 0, x1, 0); gg.add_color_stop_rgba(0, *ACC, 0); gg.add_color_stop_rgba(.5, 0.7, 0.95, 1, a); gg.add_color_stop_rgba(1, *ACC2, 0)
            cr.set_source(gg); cr.rectangle(x0, by, x1 - x0, bh); cr.fill()
    # vignette
    gg = cairo.RadialGradient(cx, H / 2, S * 0.45, cx, H / 2, max(W, H) * 0.75); gg.add_color_stop_rgba(0, 0, 0, 0, 0); gg.add_color_stop_rgba(1, 0, 0, 0, 0.55); cr.set_source(gg); cr.paint()

if __name__ == "__main__" and len(sys.argv) >= 3 and sys.argv[1] == "preview":
    out = sys.argv[2]; dur = float(sys.argv[3]) if len(sys.argv) > 3 else 8.0; W, H, FPS = 1280, 720, 30
    d = tempfile.mkdtemp()
    for i in range(int(dur * FPS)):
        s = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H); frame(cairo.Context(s), W, H, i / FPS); s.write_to_png("%s/%05d.png" % (d, i))
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-framerate", str(FPS), "-i", d + "/%05d.png", "-c:v", "libx264", "-crf", "17", "-pix_fmt", "yuv420p", out], check=True)
    print("ok", out)
