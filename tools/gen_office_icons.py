#!/usr/bin/env python3
"""Draws the Minesword Office logo and the icon of each app (original artwork, SVG). Run from the repo root; output goes into the image's icon theme."""
import os, sys
sys.path.insert(0, "config/includes.chroot_after_packages/usr/lib/lmg/office")
import office_core as O
OUT = "config/includes.chroot_after_packages/usr/share/icons/hicolor/scalable/apps"
W = "#ffffff"
def shade(h, f):
    r, g, b = (int(h[i:i + 2], 16) for i in (1, 3, 5)); return "#%02x%02x%02x" % tuple(max(0, min(255, int(c * f))) for c in (r, g, b))
def frame(c, inner, gid):
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256" viewBox="0 0 256 256"><defs><linearGradient id="%s" x1="0" y1="0" x2="1" y2="1">'
            '<stop offset="0" stop-color="%s"/><stop offset="1" stop-color="%s"/></linearGradient></defs>'
            '<rect x="12" y="12" width="232" height="232" rx="54" fill="url(#%s)"/>%s</svg>') % (gid, shade(c, 1.15), shade(c, 0.72), gid, inner)
GLYPH = {
    "doc": '<path d="M78 56h70l38 38v106H78z" fill="#fff"/><path d="M148 56v38h38z" fill="#fff" opacity=".55"/>' + "".join('<rect x="98" y="%d" width="%d" height="9" rx="4.5" fill="%%s"/>' % (y, w) for y, w in ((112, 66), (132, 66), (152, 66), (172, 40))),
    "sheet": '<rect x="64" y="64" width="128" height="128" rx="14" fill="#fff"/>' + '<path d="M64 106h128M64 149h128M107 64v128M149 64v128" stroke="%s" stroke-width="8"/>',
    "slide": '<rect x="58" y="72" width="140" height="94" rx="12" fill="#fff"/><path d="M128 166v26M100 196h56" stroke="#fff" stroke-width="10" stroke-linecap="round"/><rect x="82" y="124" width="18" height="24" rx="4" fill="%s"/><rect x="112" y="108" width="18" height="40" rx="4" fill="%s"/><rect x="142" y="92" width="18" height="56" rx="4" fill="%s"/>',
    "base": '<ellipse cx="128" cy="84" rx="56" ry="20" fill="#fff"/><path d="M72 84v88c0 11 25 20 56 20s56-9 56-20V84c0 11-25 20-56 20S72 95 72 84z" fill="#fff"/><path d="M72 128c0 11 25 20 56 20s56-9 56-20" fill="none" stroke="%s" stroke-width="8"/>',
    "draw": '<rect x="62" y="62" width="64" height="64" rx="12" fill="#fff"/><circle cx="178" cy="98" r="34" fill="#fff" opacity=".85"/><path d="M128 188l34-52 34 52z" fill="#fff"/><path d="M126 94h18" stroke="#fff" stroke-width="8"/>',
    "math": '<path d="M64 140l22-8 22 52 36-120h50" fill="none" stroke="#fff" stroke-width="14" stroke-linecap="round" stroke-linejoin="round"/><path d="M146 126l40 40m0-40l-40 40" stroke="#fff" stroke-width="12" stroke-linecap="round" opacity=".9"/>',
    "pdf": '<path d="M78 56h70l38 38v106H78z" fill="#fff"/><path d="M148 56v38h38z" fill="#fff" opacity=".55"/><text x="132" y="168" font-family="sans-serif" font-weight="800" font-size="40" text-anchor="middle" fill="%s">PDF</text>',
}
def app_icon(a):
    g = GLYPH[a["id"]]; c = shade(a["color"], 0.8)
    return frame(a["color"], g.replace("%s", c) if "%s" in g and a["id"] not in ("slide",) else (g % (c, c, c) if a["id"] == "slide" else g), "g" + a["id"])
def logo():
    # a page with a folded corner whose edge is a blade: one diagonal stroke through a letter M
    inner = ('<path d="M66 54h86l42 42v106H66z" fill="#fff"/><path d="M152 54v42h42z" fill="#bcd3f5"/>'
             '<path d="M90 176V118l38 40 38-40v58" fill="none" stroke="#1d4ed8" stroke-width="15" stroke-linecap="round" stroke-linejoin="round"/>'
             '<path d="M170 60L90 228" stroke="#14b8a6" stroke-width="0"/>'
             '<rect x="78" y="204" width="100" height="9" rx="4.5" fill="#14b8a6"/>')
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256" viewBox="0 0 256 256"><defs><linearGradient id="gl" x1="0" y1="0" x2="1" y2="1">'
            '<stop offset="0" stop-color="#2563eb"/><stop offset="1" stop-color="#0f766e"/></linearGradient></defs><rect x="12" y="12" width="232" height="232" rx="54" fill="url(#gl)"/>%s</svg>') % inner
if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    open(os.path.join(OUT, "minesword-office.svg"), "w").write(logo())
    for a in O.APPS: open(os.path.join(OUT, "minesword-office-%s.svg" % a["id"]), "w").write(app_icon(a))
    print("wrote", len(O.APPS) + 1, "icons")
