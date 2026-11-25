#!/usr/bin/env python3
"""Draws the Minesword Office logo and the icon of each app (original artwork, SVG). Run from the repo root; output goes into the image's icon theme."""
import os, sys
sys.path.insert(0, "config/includes.chroot_after_packages/usr/lib/lmg/office")
import office_core as O
OUT = "config/includes.chroot_after_packages/usr/share/icons/hicolor/scalable/apps"
def shade(h, f):
    r, g, b = (int(h[i:i + 2], 16) for i in (1, 3, 5)); return "#%02x%02x%02x" % tuple(max(0, min(255, int(c * f))) for c in (r, g, b))
DEFS = ('<filter id="sh" x="-20%" y="-20%" width="140%" height="150%"><feDropShadow dx="0" dy="6" stdDeviation="6" flood-color="#000" flood-opacity=".28"/></filter>'
        '<filter id="sh2" x="-20%" y="-20%" width="140%" height="150%"><feDropShadow dx="0" dy="3" stdDeviation="3" flood-color="#000" flood-opacity=".22"/></filter>'
        '<linearGradient id="gloss" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".38"/><stop offset=".55" stop-color="#fff" stop-opacity=".06"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>')
def tile(c1, c2, inner, gid="g"):
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256" viewBox="0 0 256 256"><defs>%s<linearGradient id="%s" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="%s"/><stop offset="1" stop-color="%s"/></linearGradient>'
            '<clipPath id="cp"><rect x="14" y="14" width="228" height="228" rx="56"/></clipPath></defs><rect x="14" y="14" width="228" height="228" rx="56" fill="url(#%s)" filter="url(#sh)"/>'
            '<g clip-path="url(#cp)"><ellipse cx="128" cy="2" rx="190" ry="110" fill="url(#gloss)"/><circle cx="230" cy="250" r="110" fill="#fff" opacity=".06"/></g>'
            '<rect x="15" y="15" width="226" height="226" rx="55" fill="none" stroke="#fff" stroke-opacity=".28" stroke-width="2"/>%s</svg>') % (DEFS, gid, c1, c2, gid, inner)
PAGE = '<path d="M78 52h68l40 40v112a10 10 0 0 1-10 10H78a10 10 0 0 1-10-10V62a10 10 0 0 1 10-10z" fill="#fff"/><path d="M146 52v30a10 10 0 0 0 10 10h30z" fill="%s" opacity=".35"/>'
def glyph(a):
    c = a["color"]; d = shade(c, .78); k = a["id"]
    if k == "doc": return '<g filter="url(#sh2)">' + PAGE % d + "".join('<rect x="88" y="%d" width="%d" height="9" rx="4.5" fill="%s"/>' % (y, w, c) for y, w in ((112, 80), (132, 80), (152, 80), (172, 48))) + '<rect x="88" y="96" width="34" height="9" rx="4.5" fill="%s"/></g>' % d
    if k == "sheet": return ('<g filter="url(#sh2)"><rect x="60" y="62" width="136" height="132" rx="16" fill="#fff"/><rect x="60" y="62" width="136" height="30" rx="16" fill="%s"/><rect x="60" y="76" width="136" height="16" fill="%s"/>'
                             '<path d="M60 128h136M60 160h136M105 92v102M150 92v102" stroke="%s" stroke-width="6" stroke-opacity=".7"/><rect x="108" y="131" width="39" height="26" fill="%s" opacity=".25"/></g>') % (d, d, c, c)
    if k == "slide": return ('<g filter="url(#sh2)"><rect x="54" y="68" width="148" height="100" rx="14" fill="#fff"/><path d="M128 168v24M98 198h60" stroke="#fff" stroke-width="10" stroke-linecap="round"/>'
                             '<rect x="80" y="126" width="20" height="26" rx="5" fill="%s"/><rect x="112" y="108" width="20" height="44" rx="5" fill="%s"/><rect x="144" y="88" width="20" height="64" rx="5" fill="%s"/></g>') % (shade(c, 1.1), c, d)
    if k == "base": return ('<g filter="url(#sh2)"><path d="M70 84v90c0 12 26 22 58 22s58-10 58-22V84z" fill="#fff"/><ellipse cx="128" cy="84" rx="58" ry="22" fill="#fff"/><ellipse cx="128" cy="84" rx="58" ry="22" fill="%s" opacity=".18"/>'
                           '<path d="M70 118c0 12 26 22 58 22s58-10 58-22M70 152c0 12 26 22 58 22s58-10 58-22" fill="none" stroke="%s" stroke-width="7"/></g>') % (c, c)
    if k == "draw": return ('<g filter="url(#sh2)"><rect x="58" y="60" width="68" height="68" rx="14" fill="#fff"/><circle cx="180" cy="96" r="36" fill="#fff" fill-opacity=".88"/><path d="M128 194l36-58 36 58z" fill="#fff"/>'
                            '<path d="M126 94h18" stroke="#fff" stroke-width="8"/><path d="M92 128v28q0 12 12 12h24" fill="none" stroke="#fff" stroke-width="8" stroke-linecap="round"/></g>')
    if k == "math": return ('<g filter="url(#sh2)"><path d="M60 142l22-9 24 56 38-124h56" fill="none" stroke="#fff" stroke-width="15" stroke-linecap="round" stroke-linejoin="round"/>'
                            '<path d="M150 128l40 40m0-40l-40 40" stroke="#fff" stroke-width="12" stroke-linecap="round" opacity=".92"/></g>')
    return '<g filter="url(#sh2)">' + PAGE % d + '<rect x="84" y="126" width="88" height="46" rx="10" fill="%s"/><text x="128" y="160" font-family="DejaVu Sans, Arial, sans-serif" font-weight="800" font-size="31" text-anchor="middle" fill="#fff">PDF</text></g>' % c
def logo():
    inner = ('<g filter="url(#sh)"><rect x="72" y="62" width="104" height="132" rx="14" fill="#a5f3fc" transform="rotate(-12 124 128)" opacity=".55"/>'
             '<rect x="80" y="58" width="104" height="132" rx="14" fill="#c4b5fd" transform="rotate(7 132 124)" opacity=".7"/>'
             '<path d="M78 50h72l42 42v108a12 12 0 0 1-12 12H78a12 12 0 0 1-12-12V62a12 12 0 0 1 12-12z" fill="#fff"/><path d="M150 50v32a12 12 0 0 0 12 12h30z" fill="#bfd4fb"/></g>'
             '<path d="M90 178V120l38 36 38-36v58" fill="none" stroke="url(#mg)" stroke-width="17" stroke-linecap="round" stroke-linejoin="round"/>'
             '<path d="M128 156l-38-36v26l38 36z" fill="#1e3a8a" opacity=".18"/>'
             '<rect x="88" y="196" width="80" height="8" rx="4" fill="#14b8a6"/><path d="M196 36l5 13 13 5-13 5-5 13-5-13-13-5 13-5z" fill="#fff" opacity=".9"/>')
    s = tile("#1d4ed8", "#0f766e", inner, "lg")
    return s.replace("</defs>", '<linearGradient id="mg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#2563eb"/><stop offset="1" stop-color="#7c3aed"/></linearGradient></defs>', 1)
if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    open(os.path.join(OUT, "minesword-office.svg"), "w").write(logo())
    for a in O.APPS: open(os.path.join(OUT, "minesword-office-%s.svg" % a["id"]), "w").write(tile(shade(a["color"], 1.18), shade(a["color"], .7), glyph(a), "g" + a["id"]))
    print("wrote", len(O.APPS) + 1, "icons")
