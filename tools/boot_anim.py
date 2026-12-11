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

def _noise(i, k): return (math.sin(i * 12.9898 + k * 78.233) * 43758.5453) % 1.0

def scene(cr, W, H, t, loading=True):
    global _logo, _stars
    if _logo is None: _logo = cairo.ImageSurface.create_from_png(LOGO)
    if _stars is None:
        rnd = random.Random(11); _stars = [(rnd.random() * 6.2832, rnd.random(), rnd.random() * 0.8 + 0.2) for _ in range(110)]
    S = min(W, H); cx, cy = W / 2, H / 2 - H * 0.03; R = S * 0.19; beat = (t * 2.0) % 1.0           # 120 bpm pulse
    pulse = math.exp(-beat * 5) if t > 1.3 else 0
    g = cairo.RadialGradient(cx, cy, 0, cx, cy, S * 0.95); g.add_color_stop_rgb(0, 0.02, 0.04, 0.12 + 0.05 * pulse); g.add_color_stop_rgb(1, 0, 0, 0.015); cr.set_source(g); cr.paint()
    # 0..0.25: a bright line snaps open (old-TV style) from the centre
    if t < 0.3:
        k = t / 0.3; lw = W * (0.05 + 0.95 * k ** 2); lh = 3 + 40 * k ** 3 * (1 - k)
        gg = cairo.LinearGradient(cx - lw / 2, 0, cx + lw / 2, 0); gg.add_color_stop_rgba(0, *ACC, 0); gg.add_color_stop_rgba(.5, 1, 1, 1, 1); gg.add_color_stop_rgba(1, *ACC, 0)
        cr.set_source(gg); cr.rectangle(cx - lw / 2, cy - lh / 2, lw, lh); cr.fill()
    # warp streaks: lines shooting out from the centre, fast at the start, then a steady flow
    speed = 1.0 + 5.0 * math.exp(-max(0, t - 0.15) * 2.2); alpha_w = clamp((t - 0.1) / 0.2)
    for i, (ang, d0, b) in enumerate(_stars):
        r = ((d0 + t * (0.25 + 0.9 * b) * speed * 0.35) % 1.0) ** 1.6 * S * 0.95 + R * 0.5
        ln = (4 + r * 0.16 * speed) * (0.4 + b)
        x0, y0 = cx + math.cos(ang) * r, cy + math.sin(ang) * r; x1, y1 = cx + math.cos(ang) * (r + ln), cy + math.sin(ang) * (r + ln)
        col = ACC if i % 3 else ACC2; a = alpha_w * clamp(r / (S * 0.5)) * 0.8 * b
        gg = cairo.LinearGradient(x0, y0, x1, y1); gg.add_color_stop_rgba(0, *col, 0); gg.add_color_stop_rgba(1, 0.9, 0.97, 1, a)
        cr.set_source(gg); cr.set_line_width(1 + 1.4 * b); cr.move_to(x0, y0); cr.line_to(x1, y1); cr.stroke()
    # the logo slams in at 0.25..0.6 (big -> normal, with ghosts), then a shock-wave and a flash
    L = clamp((t - 0.25) / 0.33); sc = 1 + 1.6 * (1 - L) ** 3 + 0.05 * pulse; lw_ = _logo.get_width()
    if L > 0:
        if t > 0.58:
            fl = clamp(1 - (t - 0.58) / 0.35)
            if fl > 0:
                gg = cairo.RadialGradient(cx, cy, 0, cx, cy, S * 0.7); gg.add_color_stop_rgba(0, 1, 1, 1, 0.7 * fl); gg.add_color_stop_rgba(0.35, *ACC, 0.35 * fl); gg.add_color_stop_rgba(1, *ACC, 0); cr.set_source(gg); cr.paint()
            for wv in (0, 0.12, 0.26):
                k = clamp((t - 0.58 - wv) / 0.7)
                if 0 < k < 1: cr.set_source_rgba(*(ACC if wv != 0.12 else ACC2), 0.85 * (1 - k)); cr.set_line_width(5 * (1 - k) + 1); cr.arc(cx, cy, R * (0.9 + 5 * eo(k)), 0, 6.2832); cr.stroke()
        halo = 0.20 + 0.18 * pulse
        gg = cairo.RadialGradient(cx, cy, R * 0.5, cx, cy, R * 2.1); gg.add_color_stop_rgba(0, *ACC, halo * clamp(L * 2)); gg.add_color_stop_rgba(1, *ACC, 0); cr.set_source(gg); cr.paint()
        spread = (1 - L) ** 2 * R * 0.5 + (R * 0.035 if t > 0.58 and t < 1.0 else 0)
        for dx, col in ((-spread, (1, 0.1, 0.35)), (spread, (0.1, 0.9, 1.0))):                  # chromatic split that closes up
            if spread > 0.5:
                cr.save(); cr.translate(cx + dx, cy); cr.scale(2 * R * 1.12 / lw_ * sc, 2 * R * 1.12 / lw_ * sc); cr.translate(-lw_ / 2, -lw_ / 2)
                cr.set_source_rgba(*col, 0.55); cr.mask_surface(_logo, 0, 0); cr.restore()
        cr.save(); cr.translate(cx, cy); cr.scale(2 * R * 1.12 / lw_ * sc, 2 * R * 1.12 / lw_ * sc); cr.translate(-lw_ / 2, -lw_ / 2); cr.set_source_surface(_logo, 0, 0); cr.paint_with_alpha(clamp(L * 2.5)); cr.restore()
        # fast rings around the hexagon (three speeds, segmented)
        if t > 0.7:
            ra = clamp((t - 0.7) / 0.3); cr.set_line_cap(cairo.LINE_CAP_BUTT)
            for j, (rad, sp, n, wd) in enumerate(((1.30, 3.2, 3, 4), (1.46, -2.1, 5, 3), (1.62, 1.3, 9, 2))):
                for k in range(n):
                    a0 = t * sp + k * 6.2832 / n; cr.set_source_rgba(*(ACC if j != 1 else ACC2), (0.9 - 0.2 * j) * ra); cr.set_line_width(wd); cr.arc(cx, cy, R * rad, a0, a0 + 6.2832 / n * 0.55); cr.stroke()
    # title slams in letter by letter (0.95..1.5)
    cr.select_font_face("sans-serif", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    fs = S * 0.07; cr.set_font_size(fs); title = "LMG OS"; ty = cy + R * 1.75 + fs * 0.9
    full = cr.text_extents(title).width + fs * 0.25 * (len(title) - 1); x = cx - full / 2
    for i, ch in enumerate(title):
        k = clamp((t - 0.95 - i * 0.07) / 0.18)
        if k > 0:
            cr.save(); e = cr.text_extents(ch); cr.translate(x, ty - (1 - k) * fs * 0.9); a = k
            cr.set_source_rgba(*ACC, 0.45 * a); cr.move_to(2, 2); cr.show_text(ch); cr.set_source_rgba(1, 1, 1, a); cr.move_to(0, 0); cr.show_text(ch); cr.restore()
        x += cr.text_extents(ch).x_advance + fs * 0.25
    if t > 1.5:
        cr.set_font_size(fs * 0.32); tag = "L O G I C   M I N D   G R I D"; te2 = cr.text_extents(tag); a = clamp((t - 1.5) / 0.3)
        cr.set_source_rgba(0.6, 0.82, 1, 0.85 * a); cr.move_to(cx - te2.width / 2, ty + fs * 0.75); cr.show_text(tag)
        # a light streak crosses the title now and then
        ph = ((t - 1.6) % 1.6) / 0.5
        if ph < 1:
            cr.save(); cr.rectangle(cx - full / 2 - 10, ty - fs, full + 20, fs * 1.4); cr.clip(); xs = cx - full / 2 - 40 + (full + 80) * ph
            gg = cairo.LinearGradient(xs - 30, 0, xs + 30, 0); gg.add_color_stop_rgba(0, 1, 1, 1, 0); gg.add_color_stop_rgba(.5, 1, 1, 1, 0.55); gg.add_color_stop_rgba(1, 1, 1, 1, 0); cr.set_source(gg); cr.paint(); cr.restore()
    # quick loading bar: a bright head running along the track
    if loading and t > 1.2:
        bw, bh = S * 0.46, 5; bx, by = cx - bw / 2, ty + fs * 1.5; a = clamp((t - 1.2) / 0.3)
        cr.set_source_rgba(1, 1, 1, 0.10 * a); cr.rectangle(bx, by, bw, bh); cr.fill()
        pos = ((t - 1.2) * 0.9) % 1.3 - 0.15; x0 = bx + bw * clamp(pos - 0.25, 0, 1); x1 = bx + bw * clamp(pos, 0, 1)
        if x1 > x0:
            gg = cairo.LinearGradient(x0, 0, x1, 0); gg.add_color_stop_rgba(0, *ACC2, 0); gg.add_color_stop_rgba(.7, *ACC, a); gg.add_color_stop_rgba(1, 1, 1, 1, a); cr.set_source(gg); cr.rectangle(x0, by, x1 - x0, bh); cr.fill()

def frame(cr, W, H, t, loading=True):
    """scene + screen shake on the hit, a few glitch slices right after it, scan-lines and a vignette"""
    shake = 0.0
    if 0.55 < t < 0.95: shake = math.exp(-(t - 0.55) * 9) * min(W, H) * 0.012
    cr.push_group()
    cr.translate(math.sin(t * 90) * shake, math.cos(t * 77) * shake)
    scene(cr, W, H, t, loading); src = cr.pop_group()
    cr.set_source_rgb(0, 0, 0); cr.paint()
    cr.set_source(src); cr.paint()
    if 0.58 < t < 0.95 or (1.9 < t < 1.98) or (3.4 < t < 3.46):          # glitch: horizontal bands slide sideways
        n = int(t * 40)
        for i in range(7):
            if _noise(i, n) > 0.45:
                y = _noise(i + 9, n) * H; hh = 6 + _noise(i + 3, n) * H * 0.07; off = (_noise(i + 5, n) - 0.5) * W * 0.07
                cr.save(); cr.rectangle(0, y, W, hh); cr.clip(); cr.translate(off, 0); cr.set_source(src); cr.paint(); cr.restore()
    cr.set_source_rgba(0, 0, 0, 0.10)
    for y in range(0, int(H), 4): cr.rectangle(0, y, W, 1)
    cr.fill()
    cx = W / 2; gg = cairo.RadialGradient(cx, H / 2, min(W, H) * 0.45, cx, H / 2, max(W, H) * 0.75); gg.add_color_stop_rgba(0, 0, 0, 0, 0); gg.add_color_stop_rgba(1, 0, 0, 0, 0.6); cr.set_source(gg); cr.paint()

if __name__ == "__main__" and len(sys.argv) >= 3 and sys.argv[1] == "preview":
    out = sys.argv[2]; dur = float(sys.argv[3]) if len(sys.argv) > 3 else 8.0; W, H, FPS = 1280, 720, 30
    d = tempfile.mkdtemp()
    for i in range(int(dur * FPS)):
        s = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H); frame(cairo.Context(s), W, H, i / FPS); s.write_to_png("%s/%05d.png" % (d, i))
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-framerate", str(FPS), "-i", d + "/%05d.png", "-c:v", "libx264", "-crf", "17", "-pix_fmt", "yuv420p", out], check=True)
    print("ok", out)
