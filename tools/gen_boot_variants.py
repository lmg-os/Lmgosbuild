#!/usr/bin/env python3
"""Make the coloured copies of the LMG boot / shutdown splash (usr/share/plymouth/themes/lmg-<accent>) by rotating the hue of
every picture of the blue original. Run from the repo root:  python3 tools/gen_boot_variants.py
The product name never changes: every variant is still called "LMG OS" and shows the same logo shape."""
import colorsys, os, re, shutil, sys
from PIL import Image
sys.path.insert(0, "config/includes.chroot_after_packages/usr/lib/lmg")
import look_engine as E

BASE = "config/includes.chroot_after_packages/usr/share/plymouth/themes"
SRC = BASE + "/lmg"

def shift_palette(im, delta):
    """The boot animation frames are 128-colour palette PNGs: turning the hue of the palette alone turns the whole picture (fast)."""
    pal = im.getpalette(); out = []
    for i in range(0, len(pal) - 2, 3):
        h, l, sat = colorsys.rgb_to_hls(pal[i] / 255, pal[i + 1] / 255, pal[i + 2] / 255)
        r, g, b = colorsys.hls_to_rgb((h + delta) % 1.0, l, sat); out += [round(r * 255), round(g * 255), round(b * 255)]
    im = im.copy(); im.putpalette(out); return im

def shift(im, delta):
    if im.mode == "P" and "transparency" not in im.info: return shift_palette(im, delta)
    im = im.convert("RGBA"); px = im.load(); cache = {}
    for y in range(im.height):
        for x in range(im.width):
            r, g, b, a = px[x, y]
            if a == 0: continue
            k = (r, g, b)
            if k not in cache:
                h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
                nr, ng, nb = colorsys.hls_to_rgb((h + delta) % 1.0, l, s); cache[k] = (round(nr * 255), round(ng * 255), round(nb * 255))
            nr, ng, nb = cache[k]; px[x, y] = (nr, ng, nb, a)
    return im

for name, (main, _light) in E.ACCENTS.items():
    if name == "blue": continue
    dst = "%s/lmg-%s" % (BASE, name); shutil.rmtree(dst, ignore_errors=True); os.makedirs(dst)
    delta = E.hue_of(main) - E.BLUE_HUE
    for f in sorted(os.listdir(SRC)):
        sp = os.path.join(SRC, f)
        if f.endswith(".png"): shift(Image.open(sp), delta).save(os.path.join(dst, f), optimize=True)
        elif f.endswith(".plymouth") or f.endswith(".script"):
            t = re.sub(r"/themes/lmg(?![-\w])", "/themes/lmg-%s" % name, open(sp).read())
            open(os.path.join(dst, f.replace("lmg.plymouth", "lmg-%s.plymouth" % name)), "w").write(t)
    print(name, len(os.listdir(dst)))
