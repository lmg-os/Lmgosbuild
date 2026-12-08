"""LMG Game Center: the logo and its start-up animation, drawn with Cairo only (no image files, no fonts) so the same code runs
in the app, on top of a game when it starts, and in the video renderer. draw(cr, w, h, t) paints the frame at time t (seconds) on a
transparent surface. The logo comes from the PNG layers in /usr/share/lmg/game-center (core + ring); the ring spins. Palette: LMG neon blue."""
import math, random

DURATION = 4.0
CYAN, MAG, VIO, ORA, WHITE = (0.20, 0.72, 1.0), (0.10, 0.45, 1.0), (0.35, 0.55, 1.0), (0.55, 0.88, 1.0), (1, 1, 1)

def clamp(x, a=0.0, b=1.0): return a if x < a else b if x > b else x
def seg(t, a, b): return clamp((t - a) / (b - a))
def ease_out(x): return 1 - (1 - x) ** 3
def ease_in_out(x): return 3 * x * x - 2 * x ** 3
def ease_back(x, s=1.9): x -= 1; return 1 + x * x * ((s + 1) * x + s)

# ---------------- the logo: a gamepad inside an angular shield, with a lightning bolt ----------------
SHIELD = [(-1.0, -0.40), (-0.68, -0.86), (0.68, -0.86), (1.0, -0.40), (1.0, 0.34), (0.58, 0.82), (0.0, 1.0), (-0.58, 0.82), (-1.0, 0.34)]

def _shield(cr, k=1.0):
    cr.new_path()
    for i, (x, y) in enumerate(SHIELD): (cr.move_to if i == 0 else cr.line_to)(x * k, y * k)
    cr.close_path()

def _pad(cr):
    cr.new_path(); cr.move_to(-0.55, -0.22)
    cr.curve_to(-0.45, -0.30, -0.20, -0.28, -0.12, -0.22); cr.line_to(0.12, -0.22)
    cr.curve_to(0.20, -0.28, 0.45, -0.30, 0.55, -0.22)
    cr.curve_to(0.78, -0.15, 0.88, 0.30, 0.78, 0.50); cr.curve_to(0.72, 0.62, 0.58, 0.60, 0.50, 0.48)
    cr.curve_to(0.42, 0.34, 0.30, 0.28, 0.18, 0.28); cr.line_to(-0.18, 0.28)
    cr.curve_to(-0.30, 0.28, -0.42, 0.34, -0.50, 0.48); cr.curve_to(-0.58, 0.60, -0.72, 0.62, -0.78, 0.50)
    cr.curve_to(-0.88, 0.30, -0.78, -0.15, -0.55, -0.22); cr.close_path()

def _bolt(cr):
    cr.new_path()
    for i, (x, y) in enumerate([(0.05, -0.20), (-0.09, 0.07), (-0.01, 0.07), (-0.06, 0.30), (0.10, 0.00), (0.02, 0.00), (0.09, -0.20)]):
        (cr.move_to if i == 0 else cr.line_to)(x, y)
    cr.close_path()

def _glow_stroke(cr, rgb, width, a=1.0, passes=((7, .07), (3.5, .16), (1.8, .32), (1, 1))):
    for wm, am in passes:
        cr.set_source_rgba(*rgb, a * am); cr.set_line_width(width * wm); cr.stroke_preserve()
    cr.new_path()

def _grad(cr, x0, y0, x1, y1, stops):
    import cairo
    g = cairo.LinearGradient(x0, y0, x1, y1)
    for o, c, a in stops: g.add_color_stop_rgba(o, *c, a)
    return g

BLADES = [[(-1.02, -0.50), (-1.78, -0.82), (-1.48, -0.42), (-1.02, -0.20)],
          [(-1.02, -0.10), (-1.92, -0.26), (-1.52, 0.04), (-1.02, 0.14)],
          [(-1.00, 0.24), (-1.66, 0.34), (-1.36, 0.58), (-0.94, 0.44)]]

def _wings(cr, k, glow):
    """Angular wings on both sides of the shield; k 0..1 grows them out of the shield."""
    if k <= 0: return
    for side in (-1, 1):
        for bi, bl in enumerate(BLADES):
            kk = clamp(k * 1.6 - bi * 0.25)
            if kk <= 0: continue
            cr.new_path()
            for i, (x, y) in enumerate(bl):
                X = -1.02 + (x + 1.02) * kk
                if side == 1: X = -X
                (cr.move_to if i == 0 else cr.line_to)(X, y)
            cr.close_path()
            cr.set_source(_grad(cr, -1.0 * side, 0, -1.9 * side, 0, [(0, (0.22, 0.08, 0.40), .85 * kk), (1, (0.05, 0.02, 0.15), .25 * kk)])); cr.fill_preserve()
            col = (MAG, VIO, CYAN)[bi]
            _glow_stroke(cr, col, 0.022, kk * glow, passes=((5, .08), (2.4, .2), (1, .95)))

import os as _os
_LAYERS = {}
def _layer(name):
    if name not in _LAYERS:
        import cairo
        for d in (_os.environ.get("LMG_GC_DIR", ""), "/usr/share/lmg/game-center", _os.path.join(_os.path.dirname(__file__), "..", "..", "share", "lmg", "game-center")):
            p = _os.path.join(d, name + ".png")
            if d and _os.path.exists(p): _LAYERS[name] = cairo.ImageSurface.create_from_png(p); break
        else: raise FileNotFoundError(name)
    return _LAYERS[name]

def _blit(cr, surf, r, rot=0.0, alpha=1.0, add=False):
    import cairo
    s = surf.get_width(); k = 2 * r / s
    cr.save()
    if add: cr.set_operator(cairo.OPERATOR_ADD)
    cr.rotate(rot); cr.scale(k, k); cr.set_source_surface(surf, -s / 2, -s / 2); cr.paint_with_alpha(alpha); cr.restore()

def draw_logo(cr, r, build=1.0, fill=1.0, glow=1.0, pulse=0.0, rot=0.0):
    """The supplied logo at the origin; r = radius of the outer ring. build/fill fade it in, rot spins the ring."""
    a = clamp(fill) * clamp(0.25 + build)
    _blit(cr, _layer("ring"), r, rot, a)
    _blit(cr, _layer("core"), r, 0.0, a)
    if glow > 1.0: _blit(cr, _layer("core"), r, 0.0, clamp((glow - 1.0) * 0.8), add=True); _blit(cr, _layer("ring"), r, rot, clamp((glow - 1.0) * 0.6), add=True)
    if pulse > 0: _blit(cr, _layer("ring"), r, rot, 0.25 * pulse, add=True)

def orbit(cr, r, t, alpha=1.0, spin=1.0):
    """Thin segmented neon rings that circle the logo (alternating direction)."""
    import cairo
    cr.save(); cr.set_line_cap(cairo.LINE_CAP_ROUND)
    for i, (rr, n, dirn, lw, col) in enumerate(((1.12, 3, 1, 2.2, CYAN), (1.22, 5, -1, 1.6, VIO), (1.34, 2, 1, 3.0, ORA))):
        base = dirn * t * spin * (1.6 - i * 0.35)
        for j in range(n):
            a0 = base + j * 2 * math.pi / n; sw = 2 * math.pi / n * 0.52
            for wm, am in ((4, .08), (2, .22), (1, 1)):
                cr.set_source_rgba(*col, alpha * am * 0.9); cr.set_line_width(lw * wm); cr.new_path(); cr.arc(0, 0, r * rr, a0, a0 + sw); cr.stroke()
    cr.restore()

GLYPH = {
    "L": [[(0, 0), (0, 1), (0.55, 1)]], "M": [[(0, 1), (0, 0), (0.3, 0.55), (0.6, 0), (0.6, 1)]],
    "G": [[(0.58, 0.15), (0.45, 0), (0.15, 0), (0, 0.18), (0, 0.82), (0.15, 1), (0.5, 1), (0.6, 0.88), (0.6, 0.55), (0.32, 0.55)]],
    "A": [[(0, 1), (0.08, 0.35), (0.22, 0), (0.38, 0), (0.52, 0.35), (0.6, 1)], [(0.14, 0.62), (0.46, 0.62)]],
    "E": [[(0.58, 0), (0, 0), (0, 1), (0.58, 1)], [(0, 0.5), (0.45, 0.5)]],
    "C": [[(0.58, 0.15), (0.45, 0), (0.15, 0), (0, 0.18), (0, 0.82), (0.15, 1), (0.45, 1), (0.58, 0.85)]],
    "N": [[(0, 1), (0, 0), (0.6, 1), (0.6, 0)]], "T": [[(0, 0), (0.6, 0)], [(0.3, 0), (0.3, 1)]],
    "R": [[(0, 1), (0, 0), (0.45, 0), (0.6, 0.12), (0.6, 0.38), (0.45, 0.52), (0, 0.52)], [(0.3, 0.52), (0.6, 1)]],
}
NOISE = "ANTEGMCLR"

def word_width(s, h, gap):
    return sum(0.6 * h + gap for ch in s if ch != " ") - gap + sum(0.5 * h for ch in s if ch == " ")

def draw_word(cr, s, x, y, h, gap, lw, rgb_top, rgb_bot, reveal=1.0, t=0.0, scramble=0.0, glow=1.0):
    """Word with its top-left at (x, y). reveal 0..1 wipes it in from the left; scramble 0..1 shows random letters first (per letter staggered)."""
    import cairo
    rnd = random.Random(int(t * 24))
    full = word_width(s, h, gap); cx = x; cr.save()
    cr.rectangle(x - h, y - h, (full + 2 * h) * reveal, h * 3); cr.clip()
    cr.set_line_cap(cairo.LINE_CAP_ROUND); cr.set_line_join(cairo.LINE_JOIN_ROUND); n = 0
    for i, ch in enumerate(s):
        if ch == " ": cx += 0.5 * h; continue
        g = ch
        if scramble < 1.0 and clamp(scramble * (len(s) + 2) - i) < 1.0: g = rnd.choice(NOISE)
        for pl in GLYPH.get(g, GLYPH["E"]):
            cr.new_path()
            for k, (px, py) in enumerate(pl):
                X = cx + (px + (0.5 - py) * 0.22) * h; Y = y + py * h
                (cr.move_to if k == 0 else cr.line_to)(X, Y)
            cr.set_source(_grad(cr, 0, y, 0, y + h, [(0, rgb_top, 1), (1, rgb_bot, 1)]))
            for wm, am in ((3.0, .10 * glow), (1.9, .22 * glow)):
                cr.set_line_width(lw * wm); cr.set_source(_grad(cr, 0, y, 0, y + h, [(0, rgb_top, am), (1, rgb_bot, am)])); cr.stroke_preserve()
            cr.set_line_width(lw); cr.set_source(_grad(cr, 0, y, 0, y + h, [(0, WHITE, 1), (0.5, rgb_top, 1), (1, rgb_bot, 1)])); cr.stroke()
        cx += 0.6 * h + gap
    cr.restore()

# ---------------- effects ----------------
def speed_lines(cr, cx, cy, inner, outer, intensity, t, w, h):
    if intensity <= 0.01: return
    rnd = random.Random(7); cr.save(); cr.set_line_cap(1)
    for i in range(70):
        a = rnd.random() * 6.2832; ph = rnd.random(); ln = 0.25 + rnd.random() * 0.6
        p = (t * (1.4 + rnd.random()) + ph) % 1.0
        r0 = inner + (outer - inner) * p ** 1.6; r1 = r0 + (outer - inner) * ln * p
        col = (CYAN, MAG, VIO, WHITE)[i % 4]
        cr.set_source_rgba(*col, intensity * (0.15 + 0.55 * (1 - abs(p - 0.5) * 2)))
        cr.set_line_width(1 + rnd.random() * 3 * intensity)
        cr.move_to(cx + math.cos(a) * r0, cy + math.sin(a) * r0 * 0.75); cr.line_to(cx + math.cos(a) * r1, cy + math.sin(a) * r1 * 0.75); cr.stroke()
    cr.restore()

def ring(cr, cx, cy, r, a, col, lw=3):
    if a <= 0.01: return
    for wm, am in ((6, .1), (2.5, .25), (1, 1)):
        cr.set_source_rgba(*col, a * am); cr.set_line_width(lw * wm); cr.arc(cx, cy, r, 0, 6.2832); cr.stroke()

def particles(cr, cx, cy, p, w):
    if p <= 0 or p >= 1: return
    rnd = random.Random(3)
    for i in range(110):
        a = rnd.random() * 6.2832; d0 = w * (0.25 + rnd.random() * 0.5); delay = rnd.random() * 0.4
        q = clamp((p - delay) / (1 - delay)); r = d0 * (1 - ease_in_out(q))
        x, y = cx + math.cos(a) * r, cy + math.sin(a) * r * 0.7
        col = (CYAN, MAG, VIO, ORA)[i % 4]
        trail = 0.045 * w * (1 - q)
        cr.set_source_rgba(*col, 0.85 * (1 - q * q)); cr.set_line_width(2.2)
        cr.move_to(x, y); cr.line_to(x + math.cos(a) * trail, y + math.sin(a) * trail * 0.7); cr.stroke()

# ---------------- the whole animation ----------------
def draw(cr, w, h, t, background=False, fade_out=None):
    """Frame at time t. background=True paints a dark backdrop (the preview video); the app and the in-game overlay keep it transparent."""
    import cairo
    cr.save()
    if background:
        cr.set_source(_grad(cr, 0, 0, 0, h, [(0, (0.03, 0.02, 0.09), 1), (1, (0.01, 0.01, 0.04), 1)])); cr.paint()
    cx, cy = w / 2, h / 2; R = h * 0.28
    if fade_out is not None and t > fade_out: cr.push_group()
    # camera shake while the logo spins
    sh = seg(t, 1.05, 1.75); shake = math.sin(sh * 40) * (1 - sh) * sh * 14 if 0 < sh < 1 else 0
    cr.translate(shake, -shake * 0.5)
    # 0 - scan line
    s0 = seg(t, 0.0, 0.45)
    if 0 < s0 < 1:
        x = w * ease_in_out(s0); a = math.sin(s0 * math.pi)
        cr.set_source(_grad(cr, x - 160, 0, x + 12, 0, [(0, CYAN, 0), (1, CYAN, 0.8 * a)])); cr.rectangle(x - 160, cy - 2, 172, 4); cr.fill()
        cr.set_source_rgba(1, 1, 1, a); cr.arc(x, cy, 5, 0, 6.2832); cr.fill()
    # 1 - energy gathers, outline is drawn
    particles(cr, cx, cy, seg(t, 0.15, 1.0), w)
    build = ease_in_out(seg(t, 0.2, 0.95)); fill = ease_out(seg(t, 0.92, 1.12)); flash = math.sin(seg(t, 0.9, 1.15) * math.pi) if 0.9 < t < 1.15 else 0
    # position / scale / spin of the logo
    FX = 0.235
    mv = seg(t, 1.75, 2.45); mvx = ease_back(mv); lx_ = cx + (w * FX - cx) * mvx; sc = 1 - 0.18 * ease_out(mv)
    # ring rotation: slow idle, huge turbo burst, then calm clockwise drift
    spin = 0.0 + 14.0 * ease_in_out(seg(t, 0.9, 1.9)) + 0.9 * max(0.0, t - 1.9)
    intro = 1.12 - 0.12 * ease_out(seg(t, 0.92, 1.2)) if t < 1.2 else 1.0
    boost = math.sin(seg(t, 1.0, 2.2) * math.pi) if 1.0 < t < 2.2 else 0
    speed_lines(cr, lx_, cy, R * 0.9 * sc, w * 0.62, boost, t, w, h)
    # trail while it slides left
    if 0 < mv < 1:
        for k in range(1, 6):
            q = clamp(mv - k * 0.05); xx = cx + (w * FX - cx) * ease_back(q)
            cr.save(); cr.translate(xx, cy); cr.push_group(); draw_logo(cr, R * (1 - 0.18 * ease_out(q)), 1, 1, 1.0, 0, spin); cr.pop_group_to_source(); cr.paint_with_alpha(0.16 * (1 - k / 6)); cr.restore()
    # glitch split at the moment of arrival
    if 0.95 < t < 1.06:
        for dx in (-9, 9):
            cr.save(); cr.translate(cx + dx, cy); cr.push_group(); draw_logo(cr, R * intro, 1, 1, 1.0, 0, spin); cr.pop_group_to_source(); cr.paint_with_alpha(0.4); cr.restore()
    # the logo, with circles orbiting it
    cr.save(); cr.translate(lx_, cy)
    pulse = 0.5 + 0.5 * math.sin(t * 5.0) if t > 2.5 else 0
    orb = ease_out(seg(t, 0.8, 1.5))
    if orb > 0: orbit(cr, R * sc * intro, t, 0.9 * orb, 1.0 + 3.5 * boost)
    draw_logo(cr, R * sc * intro, build, fill, 1.0 + 0.6 * flash, pulse, spin)
    cr.restore()
    # flash + shock rings
    if flash > 0:
        cr.set_source(_grad(cr, 0, 0, 0, 1, [(0, WHITE, 0.0), (1, WHITE, 0.0)]))
        import cairo as c2; g = c2.RadialGradient(cx, cy, 0, cx, cy, R * 1.6); g.add_color_stop_rgba(0, 1, 1, 1, .55 * flash); g.add_color_stop_rgba(1, *CYAN, 0)
        cr.set_source(g); cr.arc(cx, cy, R * 1.6, 0, 6.2832); cr.fill()
    ring(cr, cx, cy, R * (0.8 + 3.2 * ease_out(seg(t, 0.95, 1.6))), 1 - seg(t, 0.95, 1.6) if t > 0.95 else 0, CYAN)
    ring(cr, cx, cy, R * (0.7 + 2.4 * ease_out(seg(t, 1.1, 1.8))), 0.7 * (1 - seg(t, 1.1, 1.8)) if t > 1.1 else 0, MAG, 2)
    if t > 1.85: ring(cr, w * FX, cy, R * (0.5 + 2.0 * ease_out(seg(t, 1.85, 2.5))), 0.9 * (1 - seg(t, 1.85, 2.5)), VIO, 2.5)
    # 2 - the name: LMG big, then GAME CENTER
    tx = w * 0.425
    if t > 2.0:
        big = h * 0.27; lw = big * 0.115
        draw_word(cr, "LMG", tx, cy - big * 0.78, big, big * 0.13, lw, (0.80, 1.0, 1.0), CYAN, reveal=ease_out(seg(t, 2.0, 2.6)), t=t, scramble=1.0, glow=1.0 + 0.3 * (0.5 + 0.5 * math.sin(t * 5)))
        # neon rule with a spark running along it
        ru = ease_out(seg(t, 2.35, 2.9)); ry = cy + big * 0.40; rw = word_width("GAME CENTER", h * 0.095, h * 0.028) * ru
        cr.set_source(_grad(cr, tx, 0, tx + rw + 1, 0, [(0, MAG, 1), (1, CYAN, 1)])); cr.set_line_width(3); cr.move_to(tx, ry); cr.line_to(tx + rw, ry); cr.stroke()
        cr.set_source_rgba(1, 1, 1, 1 if ru < 1 else 0); cr.arc(tx + rw, ry, 4, 0, 6.2832); cr.fill()
    if t > 2.4:
        sm = h * 0.095
        draw_word(cr, "GAME CENTER", tx, cy + big * 0.52, sm, sm * 0.30, sm * 0.12, (0.78, 0.92, 1.0), MAG, reveal=1.0, t=t, scramble=seg(t, 2.4, 3.15), glow=1.0)
    if fade_out is not None and t > fade_out:
        a = 1 - seg(t, fade_out, DURATION); cr.pop_group_to_source(); cr.paint_with_alpha(a)
    cr.restore()
