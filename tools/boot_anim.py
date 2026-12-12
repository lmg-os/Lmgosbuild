#!/usr/bin/python3.12
"""LMG OS boot animation (cairo). frame(cr, W, H, t) paints one frame.
Story: dark space with drifting light dust -> two comets race round the hexagon and collide at the bottom -> flash + shock-wave, the logo pops in
-> a light sweep crosses it -> "LMG OS" letters rise one by one -> loop: logo breathes, dashed ring turns, a light runs along the loading line.
usage: boot_anim.py preview OUT.mp4 [seconds]"""
import math, os, random, subprocess, sys, tempfile, cairo
LOGO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "config", "includes.chroot_after_packages", "usr", "share", "lmg", "branding", "logo-main.png")
ACC = (0.15, 0.62, 1.0); ACC2 = (0.45, 0.80, 1.0)
INTRO = 2.6            # seconds until the loop part starts
_logo = None; _dust = None

def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def eo(x): return 1 - (1 - clamp(x)) ** 3
def eio(x):
    x = clamp(x); return 4 * x ** 3 if x < .5 else 1 - (-2 * x + 2) ** 3 / 2
def eob(x):
    x = clamp(x); c1 = 1.9; x -= 1; return 1 + (c1 + 1) * x ** 3 + c1 * x ** 2

def hex_pts(cx, cy, r): return [(cx + r * math.cos(math.pi / 3 * i - math.pi / 2), cy + r * math.sin(math.pi / 3 * i - math.pi / 2)) for i in range(7)]
def hex_at(cx, cy, r, u):
    """point on the outline; u=0 top, going clockwise, u in 0..1"""
    p = hex_pts(cx, cy, r); k = (u % 1.0) * 6; i = min(5, int(k)); f = k - i
    return p[i][0] + (p[i + 1][0] - p[i][0]) * f, p[i][1] + (p[i + 1][1] - p[i][1]) * f

def _noise(i, k): return (math.sin(i * 12.9898 + k * 78.233) * 43758.5453) % 1.0

def glow_layer(W, H, fn, k=4):
    """draw fn on a small surface and return it (scaling it up later gives a cheap soft glow)"""
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, max(1, W // k), max(1, H // k)); c = cairo.Context(s); c.scale(1.0 / k, 1.0 / k); fn(c); return s

def add_glow(cr, W, H, fn, k=4, gain=1.0):
    s = glow_layer(W, H, fn, k); cr.save(); cr.scale(k, k); cr.set_source_surface(s, 0, 0); cr.get_source().set_filter(cairo.FILTER_BILINEAR)
    cr.set_operator(cairo.OPERATOR_ADD); cr.paint_with_alpha(clamp(gain)); cr.restore()

def dust(W, H, t):
    global _dust
    if _dust is None:
        rnd = random.Random(5); _dust = [(rnd.random(), rnd.random(), rnd.random() * 1.6 + 0.5, rnd.random() * 0.05 + 0.02, rnd.random() * 6.28) for _ in range(70)]
    return [((x + 0.02 * math.sin(t * 0.6 + ph)) % 1.0 * W, (y - t * sp) % 1.0 * H, r, 0.25 + 0.35 * (0.5 + 0.5 * math.sin(t * 1.7 + ph))) for x, y, r, sp, ph in _dust]

def text_wide(cr, s, cx, y, size, track, t0, t, rise=22, bold=True, rgb=(1, 1, 1), step=0.07, alpha=1.0):
    """letters rise and fade in one after another"""
    cr.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL); cr.set_font_size(size)
    ws = [cr.text_extents(c).x_advance for c in s]; total = sum(ws) + track * (len(s) - 1); x = cx - total / 2
    for i, c in enumerate(s):
        k = eo((t - t0 - i * step) / 0.45)
        if k > 0 and c != " ":
            cr.set_source_rgba(*rgb, k * alpha); cr.move_to(x, y + (1 - k) * rise); cr.show_text(c)
        x += ws[i] + track

def frame(cr, W, H, t):
    global _logo
    if _logo is None: _logo = cairo.ImageSurface.create_from_png(LOGO)
    S = min(W, H); cx, cy = W / 2, H * 0.44; L = S * 0.60; R = L * 0.395           # R: hexagon radius, L: logo size in px
    # -------- background
    cr.set_source_rgb(0, 0, 0); cr.paint()
    sh = math.exp(-max(0.0, t - 1.15) * 9) * 9 if t >= 1.15 else 0.0                 # camera shake at the impact
    if sh > 0.2: cr.translate(sh * math.sin(t * 91.0), sh * math.cos(t * 77.0))
    HIT = 1.15                                                                      # moment the comets meet
    pulse = 0.5 + 0.5 * math.sin((t - INTRO) * 2.4) if t > INTRO else 0.0
    # -------- comets racing round the hexagon
    if t < HIT + 0.45:
        T = clamp((t - 0.15) / (HIT - 0.15)); u = eio(T) * 0.5                       # each head covers half of the outline
        def comets(c):
            for side in (1, -1):
                N = 46
                for j in range(N):
                    k = j / N; uu = u - k * 0.22 * (0.3 + 0.7 * T)
                    if uu < 0: break
                    x0, y0 = hex_at(cx, cy, R, side * uu); x1, y1 = hex_at(cx, cy, R, side * max(0, uu - 0.006))
                    a = (1 - k) ** 1.6 * (1 - clamp((t - HIT) / 0.25))
                    c.set_source_rgba(0.3 + 0.7 * (1 - k), 0.7 + 0.3 * (1 - k), 1, a); c.set_line_width(2.5 + 7 * (1 - k)); c.set_line_cap(cairo.LINE_CAP_ROUND); c.move_to(x0, y0); c.line_to(x1, y1); c.stroke()
                if t < HIT:
                    hx, hy = hex_at(cx, cy, R, side * u); d = cairo.RadialGradient(hx, hy, 0, hx, hy, 26); d.add_color_stop_rgba(0, 1, 1, 1, 1); d.add_color_stop_rgba(.3, *ACC2, .8); d.add_color_stop_rgba(1, *ACC, 0); c.set_source(d); c.arc(hx, hy, 26, 0, 7); c.fill()
        for side in (1, -1):
            cr.set_source_rgba(*ACC, 0.28 * (1 - clamp((t - HIT) / 0.3))); cr.set_line_width(2)
            for j in range(0, 41):
                x, y = hex_at(cx, cy, R, side * u * j / 40); (cr.move_to if j == 0 else cr.line_to)(x, y)
            cr.stroke()
        comets(cr); add_glow(cr, W, H, comets, 4, 1.0)
    # -------- impact: flash + shock-waves
    ti = t - HIT
    if 0 <= ti < 1.3:
        px, py = hex_at(cx, cy, R, 0.5)
        f = math.exp(-ti * 7); d = cairo.RadialGradient(px, py, 0, px, py, S * 0.5); d.add_color_stop_rgba(0, 1, 1, 1, 0.85 * f); d.add_color_stop_rgba(.25, *ACC2, 0.5 * f); d.add_color_stop_rgba(1, *ACC, 0)
        cr.set_source(d); cr.paint()
        for dl in (0.0, 0.10, 0.20):                                                # hexagon-shaped shock-waves
            k = (ti - dl) / 0.95
            if 0 < k < 1:
                rr = R * (0.6 + 2.4 * eo(k)); cr.set_source_rgba(*ACC2, 0.8 * (1 - k) ** 2); cr.set_line_width(2 + 7 * (1 - k)); cr.set_line_join(cairo.LINE_JOIN_ROUND)
                for j, (x, y) in enumerate(hex_pts(cx, cy, rr)): (cr.move_to if j == 0 else cr.line_to)(x, y)
                cr.stroke()
        def rays(c):                                                                # rays shooting out of the logo
            for i in range(28):
                ang = i / 28 * 6.2832 + 0.3 * _noise(i, 1); k = clamp((ti - 0.02 * (i % 3)) / 0.55); n = 0.6 + 0.8 * _noise(i, 2)
                if k <= 0 or k >= 1: continue
                r0 = R * (0.9 + 2.2 * eo(k) * n); r1 = r0 + R * 0.9 * n * (1 - k) + 6
                c.set_source_rgba(0.75, 0.92, 1, 0.9 * (1 - k)); c.set_line_width(2 + 3 * n * (1 - k)); c.set_line_cap(cairo.LINE_CAP_ROUND)
                c.move_to(cx + r0 * math.cos(ang), cy + r0 * math.sin(ang)); c.line_to(cx + r1 * math.cos(ang), cy + r1 * math.sin(ang)); c.stroke()
        rays(cr); add_glow(cr, W, H, rays, 4, 0.9)
        def sparks(c):                                                              # embers thrown out of the impact point
            for i in range(70):
                ang = -math.pi / 2 + (_noise(i, 3) - 0.5) * 3.3; v = S * (0.25 + 0.75 * _noise(i, 4)); life = 0.5 + 0.7 * _noise(i, 5)
                if ti >= life: continue
                tt = ti; x = px + math.cos(ang) * v * (1 - math.exp(-tt * 3.0)) / 3.0 * 2.2; y = py + math.sin(ang) * v * (1 - math.exp(-tt * 3.0)) / 3.0 * 2.2 + 0.5 * S * 0.5 * tt * tt
                x2 = x - math.cos(ang) * v * 0.03; y2 = y - math.sin(ang) * v * 0.03; a = (1 - ti / life) ** 1.3
                c.set_source_rgba(0.7 + 0.3 * _noise(i, 6), 0.9, 1, a); c.set_line_width(2.5); c.set_line_cap(cairo.LINE_CAP_ROUND); c.move_to(x2, y2); c.line_to(x, y); c.stroke()
        sparks(cr); add_glow(cr, W, H, sparks, 4, 0.9)
    # -------- logo
    k = eob((t - HIT - 0.02) / 0.55); a = clamp((t - HIT) / 0.25)
    if a > 0:
        br = 1 + (0.018 * pulse if t > INTRO else 0)
        sc = (0.55 + 0.45 * k) * br * L / 512.0
        def draw_logo(c, alpha=1.0):
            c.save(); c.translate(cx, cy); c.scale(sc, sc); c.translate(-256, -256); c.set_source_surface(_logo, 0, 0); c.paint_with_alpha(alpha); c.restore()
        if 0 <= ti < 0.4:                                                           # RGB split glitch right after the hit
            gk = (1 - ti / 0.4) ** 2; off = 14 * gk
            for dx, col in ((-off, (1, 0.1, 0.2)), (off, (0.1, 1, 1))):
                lay = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c3 = cairo.Context(lay); c3.translate(dx, 0); draw_logo(c3, 1.0)
                c3.identity_matrix(); c3.set_operator(cairo.OPERATOR_IN); c3.set_source_rgba(*col, 0.55 * gk); c3.paint()
                cr.set_source_surface(lay, 0, 0); cr.set_operator(cairo.OPERATOR_ADD); cr.paint(); cr.set_operator(cairo.OPERATOR_OVER)
        draw_logo(cr, a)
        add_glow(cr, W, H, lambda c: draw_logo(c, 1.0), 4, a * (0.55 + 0.35 * pulse))     # neon bloom that breathes
        # light sweep across the logo (masked by the logo's own alpha)
        ts = (t - (HIT + 0.55)) / 0.7 if t < HIT + 2.0 else ((t - HIT - 2.0) % 2.4) / 0.7      # first sweep, then it repeats
        if 0 < ts < 1:
            lay = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c2 = cairo.Context(lay); xx = cx - L * 0.8 + eio(ts) * L * 1.6
            gg = cairo.LinearGradient(xx - 70, cy - 70, xx + 70, cy + 70); gg.add_color_stop_rgba(0, 1, 1, 1, 0); gg.add_color_stop_rgba(.5, 1, 1, 1, 0.95); gg.add_color_stop_rgba(1, 1, 1, 1, 0)
            c2.set_source(gg); c2.paint(); c2.set_operator(cairo.OPERATOR_DEST_IN); draw_logo(c2, 1.0)
            cr.set_source_surface(lay, 0, 0); cr.set_operator(cairo.OPERATOR_ADD); cr.paint(); cr.set_operator(cairo.OPERATOR_OVER)
    # -------- loading: a row of capsules, a bright wave runs through them (appears under the logo)
    la = eo((t - (HIT + 0.9)) / 0.6)
    if la > 0:
        N = 26; cw = S * 0.0135; gap = S * 0.0115; tot = N * cw + (N - 1) * gap; x0 = cx - tot / 2; y0 = cy + R + S * 0.115; ch = S * 0.036
        head = ((t - HIT - 0.9) * 0.55) % 1.4 - 0.2                                 # runs a little past both ends, then starts again
        def caps(c, boost=1.0):
            for i in range(N):
                u = i / (N - 1); d = (u - head) / 0.11; w = math.exp(-d * d) if d < 0 else math.exp(-d * d * 0.35)     # sharp front, long tail
                a = (0.10 + 0.9 * w) * la * boost; hgt = ch * (0.55 + 0.45 * w)
                x = x0 + i * (cw + gap); y = y0 + ch / 2 - hgt / 2
                c.set_source_rgba(0.12 + 0.55 * w, 0.55 + 0.4 * w, 1, a); r = cw / 2
                c.new_sub_path(); c.arc(x + r, y + r, r, math.pi, 0); c.arc(x + r, y + hgt - r, r, 0, math.pi); c.close_path(); c.fill()
        caps(cr); add_glow(cr, W, H, lambda c: caps(c, 1.0), 4, 0.9)

def render_png(path, W, H, t):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); cr = cairo.Context(s); frame(cr, W, H, t); s.write_to_png(path)

def preview(out, seconds=6.0, W=1280, H=720, fps=30):
    d = tempfile.mkdtemp(); n = int(seconds * fps)
    for i in range(n): render_png(os.path.join(d, "f%04d.png" % i), W, H, i / fps)
    subprocess.check_call(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(fps), "-i", os.path.join(d, "f%04d.png"), "-c:v", "libx264", "-crf", "17", "-pix_fmt", "yuv420p", "-preset", "fast", out])

if __name__ == "__main__":
    if sys.argv[1:2] == ["preview"]: preview(sys.argv[2], float(sys.argv[3]) if len(sys.argv) > 3 else 6.0)
    elif sys.argv[1:2] == ["png"]: render_png(sys.argv[2], 1280, 720, float(sys.argv[3]))
