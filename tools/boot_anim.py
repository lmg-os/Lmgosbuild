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
    S = min(W, H); cx, cy = W / 2, H * 0.40; L = S * 0.60; R = L * 0.395           # R: hexagon radius, L: logo size in px
    # -------- background
    g = cairo.RadialGradient(cx, cy, 0, cx, cy, S * 1.1); g.add_color_stop_rgb(0, 0.025, 0.06, 0.14); g.add_color_stop_rgb(0.6, 0.008, 0.02, 0.06); g.add_color_stop_rgb(1, 0, 0.004, 0.02)
    cr.set_source(g); cr.paint()
    # soft light dust
    for x, y, r, a in dust(W, H, t):
        d = cairo.RadialGradient(x, y, 0, x, y, r * 3); d.add_color_stop_rgba(0, 0.6, 0.85, 1, a * min(1, t / 0.6)); d.add_color_stop_rgba(1, 0.2, 0.5, 1, 0); cr.set_source(d); cr.arc(x, y, r * 3, 0, 7); cr.fill()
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
        for w, dl in ((0, 0.0), (1, 0.12)):
            k = (ti - dl) / 1.0
            if 0 < k < 1:
                rr = R * 0.2 + R * 2.6 * eo(k); cr.set_source_rgba(*ACC2, 0.7 * (1 - k) ** 2); cr.set_line_width(3 + 7 * (1 - k)); cr.arc(cx, cy, rr, 0, 7); cr.stroke()
    # -------- logo
    k = eob((t - HIT - 0.02) / 0.55); a = clamp((t - HIT) / 0.25)
    if a > 0:
        br = 1 + (0.018 * pulse if t > INTRO else 0)
        sc = (0.55 + 0.45 * k) * br * L / 512.0
        def draw_logo(c, alpha=1.0):
            c.save(); c.translate(cx, cy); c.scale(sc, sc); c.translate(-256, -256); c.set_source_surface(_logo, 0, 0); c.paint_with_alpha(alpha); c.restore()
        # halo behind logo
        hh = 0.55 + 0.25 * pulse; d = cairo.RadialGradient(cx, cy, R * 0.6, cx, cy, R * 2.3); d.add_color_stop_rgba(0, *ACC, 0.30 * hh * a); d.add_color_stop_rgba(1, *ACC, 0); cr.set_source(d); cr.paint()
        draw_logo(cr, a)
        # light sweep across the logo (masked by the logo's own alpha)
        ts = (t - (HIT + 0.55)) / 0.7
        if 0 < ts < 1:
            lay = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c2 = cairo.Context(lay); xx = cx - L * 0.8 + eio(ts) * L * 1.6
            gg = cairo.LinearGradient(xx - 70, cy - 70, xx + 70, cy + 70); gg.add_color_stop_rgba(0, 1, 1, 1, 0); gg.add_color_stop_rgba(.5, 1, 1, 1, 0.95); gg.add_color_stop_rgba(1, 1, 1, 1, 0)
            c2.set_source(gg); c2.paint(); c2.set_operator(cairo.OPERATOR_DEST_IN); draw_logo(c2, 1.0)
            cr.set_source_surface(lay, 0, 0); cr.set_operator(cairo.OPERATOR_ADD); cr.paint(); cr.set_operator(cairo.OPERATOR_OVER)
    # -------- dashed orbit ring + orbiting spark (from the loop on, fades in)
    ra = clamp((t - (HIT + 0.9)) / 0.6)
    if ra > 0:
        rr = R * 1.32; rot = (t - HIT) * 0.9
        cr.save(); cr.set_source_rgba(*ACC2, 0.45 * ra); cr.set_line_width(2); cr.set_dash([6, 14], rot * 60); cr.arc(cx, cy, rr, 0, 7); cr.stroke(); cr.restore()
        for n in range(3):
            ang = rot * 1.6 + n * 2.0944; sx, sy = cx + rr * math.cos(ang), cy + rr * math.sin(ang)
            def spark(c, sx=sx, sy=sy):
                d = cairo.RadialGradient(sx, sy, 0, sx, sy, 20); d.add_color_stop_rgba(0, 1, 1, 1, 1); d.add_color_stop_rgba(.35, *ACC2, .7); d.add_color_stop_rgba(1, *ACC, 0); c.set_source(d); c.arc(sx, sy, 20, 0, 7); c.fill()
            cr.save(); cr.set_source_rgba(0, 0, 0, 0); cr.restore(); spark(cr)
    # -------- title
    ty = cy + R + S * 0.17
    if t > HIT + 0.8:
        def title(c, g=1.0): text_wide(c, "LMG OS", cx, ty, S * 0.095, S * 0.024, HIT + 0.8, t, rise=S * 0.035, alpha=g)
        title(cr)
        add_glow(cr, W, H, lambda c: title(c, 0.9), 4, 0.8)
        # thin line grows from the centre, then the tagline
        lk = eo((t - (HIT + 1.25)) / 0.5); lw = S * 0.46 * lk
        gl = cairo.LinearGradient(cx - lw / 2, 0, cx + lw / 2, 0); gl.add_color_stop_rgba(0, *ACC, 0); gl.add_color_stop_rgba(.5, *ACC2, 0.9); gl.add_color_stop_rgba(1, *ACC, 0)
        cr.set_source(gl); cr.rectangle(cx - lw / 2, ty + S * 0.028, lw, 2); cr.fill()
        text_wide(cr, "MINESWORD TEAM", cx, ty + S * 0.075, S * 0.026, S * 0.012, HIT + 1.35, t, rise=S * 0.015, bold=False, rgb=(0.62, 0.8, 1.0), step=0.04, alpha=0.9)
    # -------- loading line (after the intro): a light runs back and forth
    if t > INTRO - 0.3:
        la = clamp((t - (INTRO - 0.3)) / 0.5); by = H * 0.935; bw = S * 0.6; bx = cx - bw / 2
        cr.set_source_rgba(1, 1, 1, 0.08 * la); cr.rectangle(bx, by, bw, 3); cr.fill()
        ph = (t - INTRO) / 1.7; p = 0.5 - 0.5 * math.cos(ph * math.pi * 2 * 0.5 * 2) if False else (math.sin(ph * math.pi) ** 2 if False else (ph % 2.0)); p = p if p < 1 else 2 - p; p = eio(p)
        hx = bx + bw * (0.12 + 0.76 * p) ; hw = bw * 0.26
        def runner(c):
            gg = cairo.LinearGradient(hx - hw, 0, hx + hw, 0); gg.add_color_stop_rgba(0, *ACC, 0); gg.add_color_stop_rgba(.5, 0.85, 0.95, 1, la); gg.add_color_stop_rgba(1, *ACC, 0); c.set_source(gg); c.rectangle(hx - hw, by - 1, hw * 2, 5); c.fill()
        runner(cr); add_glow(cr, W, H, runner, 4, 0.9)
    # -------- vignette
    v = cairo.RadialGradient(W / 2, H / 2, S * 0.55, W / 2, H / 2, S * 1.25); v.add_color_stop_rgba(0, 0, 0, 0, 0); v.add_color_stop_rgba(1, 0, 0, 0, 0.55); cr.set_source(v); cr.paint()

def render_png(path, W, H, t):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); cr = cairo.Context(s); frame(cr, W, H, t); s.write_to_png(path)

def preview(out, seconds=6.0, W=1280, H=720, fps=30):
    d = tempfile.mkdtemp(); n = int(seconds * fps)
    for i in range(n): render_png(os.path.join(d, "f%04d.png" % i), W, H, i / fps)
    subprocess.check_call(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(fps), "-i", os.path.join(d, "f%04d.png"), "-c:v", "libx264", "-crf", "17", "-pix_fmt", "yuv420p", "-preset", "fast", out])

if __name__ == "__main__":
    if sys.argv[1:2] == ["preview"]: preview(sys.argv[2], float(sys.argv[3]) if len(sys.argv) > 3 else 6.0)
    elif sys.argv[1:2] == ["png"]: render_png(sys.argv[2], 1280, 720, float(sys.argv[3]))
