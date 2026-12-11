"""The small "GAME BOOST" card that slides in at the top left while a game starts. Tiny picture (about 380x118), so drawing it live is cheap even on a Celeron.
draw(cr, w, h, t, game, rows, accent) ; rows = [(label, text)] what really happened ; DURATION seconds."""
import math, cairo

DURATION = 4.4
W, H = 380, 118
ACC = (0.15, 0.72, 1.0)                       # the accent; the caller can pass its own (tinted) colour

def ease_out_back(x):
    c1 = 1.4; x -= 1; return 1 + (c1 + 1) * x ** 3 + c1 * x ** 2
def ease_in(x): return x * x * x
def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def _rr(cr, x, y, w, h, r):
    cr.new_sub_path(); cr.arc(x + w - r, y + r, r, -math.pi / 2, 0); cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi); cr.arc(x + r, y + r, r, math.pi, 1.5 * math.pi); cr.close_path()

def draw(cr, w, h, t, game="GAME", rows=None, acc=ACC):
    rows = (rows or [("CPU", "PERFORMANCE"), ("GPU", "BOOST"), ("RAM", "CLEANED")])[:3]
    # slide in (0..0.55) from the left edge, out (3.85..4.4)
    k = ease_out_back(clamp(t / 0.55)) if t < 3.85 else 1 - ease_in(clamp((t - 3.85) / 0.55))
    ox = -(w + 30) * (1 - k); cr.save(); cr.translate(ox, 0)
    a = clamp(t / 0.25) * (1 - clamp((t - 4.1) / 0.3))
    # glow + body
    for i, al in ((10, .05), (6, .09), (3, .16)):
        _rr(cr, 4 - i, 4 - i, w - 8 + 2 * i, h - 8 + 2 * i, 18 + i); cr.set_source_rgba(*acc, al * a); cr.fill()
    _rr(cr, 4, 4, w - 8, h - 8, 18); g = cairo.LinearGradient(0, 0, w, h); g.add_color_stop_rgba(0, 0.03, 0.05, 0.11, 0.93 * a); g.add_color_stop_rgba(1, 0.06, 0.03, 0.14, 0.93 * a)
    cr.set_source(g); cr.fill_preserve(); cr.set_source_rgba(*acc, 0.95 * a); cr.set_line_width(1.8); cr.stroke()
    # a light sweep over the card once it has arrived
    sw = clamp((t - 0.5) / 0.7)
    if 0 < sw < 1:
        cr.save(); _rr(cr, 4, 4, w - 8, h - 8, 18); cr.clip(); x = -60 + (w + 120) * sw
        gg = cairo.LinearGradient(x - 40, 0, x + 40, 0); gg.add_color_stop_rgba(0, 1, 1, 1, 0); gg.add_color_stop_rgba(.5, 1, 1, 1, 0.22); gg.add_color_stop_rgba(1, 1, 1, 1, 0)
        cr.set_source(gg); cr.paint(); cr.restore()
    # spinning ring with a bolt
    cx, cy, r = 52, h / 2, 26
    cr.set_source_rgba(1, 1, 1, 0.08 * a); cr.set_line_width(5); cr.arc(cx, cy, r, 0, 6.2832); cr.stroke()
    ang = t * 5.0; cr.set_line_cap(cairo.LINE_CAP_ROUND)
    for j in range(3):
        cr.set_source_rgba(*acc, (0.95 - 0.3 * j) * a); cr.set_line_width(5); cr.arc(cx, cy, r, ang + j * 2.1, ang + j * 2.1 + 1.1); cr.stroke()
    pulse = 1 + 0.06 * math.sin(t * 8); cr.save(); cr.translate(cx, cy); cr.scale(pulse, pulse)
    cr.move_to(3, -15); cr.line_to(-9, 3); cr.line_to(-1, 3); cr.line_to(-4, 15); cr.line_to(9, -4); cr.line_to(1, -4); cr.close_path()
    cr.set_source_rgba(1, 1, 1, 0.95 * a); cr.fill(); cr.restore()
    # title typed in, game name
    cr.select_font_face("sans-serif", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); cr.set_font_size(20)
    title = "GAME BOOST"; n = int(clamp((t - 0.45) / 0.6) * len(title) + 0.001)
    cr.set_source_rgba(*acc, 0.35 * a); cr.move_to(108, 38); cr.show_text(title[:n]); cr.set_source_rgba(1, 1, 1, a); cr.move_to(107, 37); cr.show_text(title[:n])
    cr.set_font_size(12); cr.set_source_rgba(*acc, 0.95 * a); cr.move_to(108, 55); cr.show_text(str(game)[:30].upper())
    # three rows, each switches from ... to a check one after the other, with its own tiny bar
    y = 70
    for i, (lab, txt) in enumerate(rows):
        t0 = 1.05 + i * 0.55; p = clamp((t - t0) / 0.5); done = p >= 1
        cr.set_font_size(11); cr.set_source_rgba(0.7, 0.8, 1, 0.75 * a * clamp((t - t0 + 0.2) / 0.2)); cr.move_to(108, y + 8); cr.show_text(lab)
        bx, bw = 142, 70; _rr(cr, bx, y, bw, 8, 4); cr.set_source_rgba(1, 1, 1, 0.1 * a); cr.fill()
        if p > 0: _rr(cr, bx, y, bw * p, 8, 4); cr.set_source_rgba(*acc, a); cr.fill()
        cr.set_source_rgba((0.3 if done else 0.8), (1.0 if done else 0.9), (0.6 if done else 1.0), (1.0 if done else 0.5) * a * clamp((t - t0) / 0.2)); cr.move_to(bx + bw + 10, y + 8)
        cr.show_text(("✓ " if done else "") + str(txt)[:18])
        y += 14
    cr.restore()
