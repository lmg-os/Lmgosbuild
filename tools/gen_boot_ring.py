#!/usr/bin/python3.12
"""Boot splash shock-wave rings that reach the screen edge. The 320 px animation frames cut their own rings off at the frame border, so the frames
are made without rings and the rings are drawn here as pre-rendered arc pieces (nothing is scaled while booting = no lag).
Run from the repo root:  python3 tools/gen_boot_ring.py   then  python3 tools/gen_boot_variants.py"""
import glob, math, os, re, sys, tempfile
import cairo
sys.path.insert(0, "tools")
import boot_anim as A

D = "config/includes.chroot_after_packages/usr/share/plymouth/themes/lmg/"
SIZE, FPS = 320, 25
HIT = 1.15
R = SIZE * 0.60 * 0.395                    # hexagon radius in the frames
CY = SIZE * 0.44 - SIZE / 2                # ring centre, relative to the screen centre
RADII = list(range(20, 850, 30)) + list(range(880, 1180, 60))

# ---- the frames where 2.0 had rings, now without them
class NoRing(cairo.Context):
    pass
src = open("tools/boot_anim.py").read()
a = "cr.arc(cx, cy, rr, 0, 7); cr.stroke()"
assert src.count(a) == 1
noring = {"__file__": os.path.abspath("tools/boot_anim.py"), "__name__": "noring"}
exec(compile(src.replace(a, "cr.new_path()"), "boot_anim_noring", "exec"), noring)
with tempfile.TemporaryDirectory() as t:
    noring["frames"](t, SIZE, FPS)
    for i in range(int(HIT * FPS), int((HIT + 1.2) * FPS)):
        os.replace("%s/bi-%d.png" % (t, i), D + "bi-%d.png" % i)

# ---- ring pieces
for f in glob.glob(D + "rg-*.png") + glob.glob(D + "burst.png"):
    os.remove(f)
table = []
for i, r in enumerate(RADII):
    n = max(8, math.ceil(2 * math.pi * r / 200))
    width = 9 - 5 * min(1.0, r / 850)
    table.append("RN[%d] = %d; RR[%d] = %d;" % (i, n, i, r))
    for j in range(n):
        a0, a1 = 2 * math.pi * j / n, 2 * math.pi * (j + 1) / n + 0.6 / r
        pts = [(r * math.cos(a0 + (a1 - a0) * k / 24), r * math.sin(a0 + (a1 - a0) * k / 24)) for k in range(25)]
        m = width / 2 + 2
        x0, y0 = math.floor(min(p[0] for p in pts) - m), math.floor(min(p[1] for p in pts) - m)
        w, h = math.ceil(max(p[0] for p in pts) + m) - x0, math.ceil(max(p[1] for p in pts) + m) - y0
        s = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
        cr = cairo.Context(s)
        cr.set_source_rgb(*A.ACC2)
        cr.set_line_width(width)
        cr.arc(-x0, -y0, r, a0, a1)
        cr.stroke()
        s.write_to_png(D + "rg-%d-%d.png" % (i, j))
        table.append("RX[%d][%d] = %d; RY[%d][%d] = %d;" % (i, j, x0, i, j, y0))

block = """# >>> rings (tools/gen_boot_ring.py)
NR = %d;
%s
RMAXN = %d;
if (!shutting) {
  for (i = 0; i < NR; i++) for (j = 0; j < RN[i]; j++) rg[i][j] = Image("rg-" + i + "-" + j + ".png");
  for (w = 0; w < 2; w++) for (j = 0; j < RMAXN; j++) { rs[w][j] = Sprite(); rs[w][j].SetZ(5); rs[w][j].SetOpacity(0); }
}
last[0] = -1; last[1] = -1;
REND = Math.Sqrt(W * W + H * H) / 2 + 30;
CX = Math.Int(W / 2);
CY = Math.Int(H / 2) - %d;
fun ring(w, k) {
  p = (k / %d.0 - %s - w * 0.12) / 1.2;
  i = -1;
  if (p > 0 && p < 1) {
    e = 1 - (1 - p) * (1 - p);
    r = %d + (REND - %d) * e;
    i = 0;
    while (i < NR - 1 && RR[i] < r) i++;
  }
  if (i != global.last[w]) {
    for (j = 0; j < RMAXN; j++) {
      if (i >= 0 && j < RN[i]) {
        rs[w][j].SetImage(rg[i][j]);
        rs[w][j].SetX(CX + RX[i][j]);
        rs[w][j].SetY(CY + RY[i][j]);
      } else rs[w][j].SetOpacity(0);
    }
    global.last[w] = i;
  }
  if (i >= 0) for (j = 0; j < RN[i]; j++) rs[w][j].SetOpacity(0.75 * (1 - p));
}
# <<< rings
""" % (len(RADII), "\n".join(table), max(max(8, math.ceil(2 * math.pi * r / 200)) for r in RADII), round(-CY), FPS, HIT, RADII[0], RADII[0])

s = open(D + "lmg.script").read()
s = re.sub(r"ring_s = Sprite\(\);\nring_s\.SetZ\(-1\);\nring_img = Image\(\"burst\.png\"\);\nRING_END = [^\n]*\n", "", s)
s = re.sub(r"    if \(!shutting && k >= 34 && k < 70\) \{.*?\} else ring_s\.SetOpacity\(0\);\n", "    ring(0, k);\n    ring(1, k);\n", s, flags=re.S)
s = re.sub(r"# >>> rings.*?# <<< rings\n", "", s, flags=re.S)
assert "ring_s" not in s and s.count("    ring(0, k);") == 1
s = s.replace("t = 0;\nfun refresh", block + "t = 0;\nfun refresh")
open(D + "lmg.script", "w").write(s)
print(len(glob.glob(D + "rg-*.png")), "ring pieces")
