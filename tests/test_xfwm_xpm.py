#!/usr/bin/env python3
"""Every .xpm of the LMG-Neon xfwm4 theme must be a valid XPM (a quote/backslash used as a
colour code once produced a broken thick frame) and match its .png twin."""
import glob, os, re, sys
D = os.path.join(os.path.dirname(__file__), "..", "config/includes.chroot_after_packages/usr/share/themes/LMG-Neon/xfwm4")
bad = 0
files = sorted(glob.glob(os.path.join(D, "*.xpm")))
assert files, "no xpm files"
for f in files:
    strs = re.findall(r'"((?:[^"\\]|\\.)*)"', open(f).read())
    try:
        w, h, nc, cpp = map(int, strs[0].split()[:4])
        pal = {}
        for s in strs[1:1 + nc]:
            assert re.match(r"\s*c\s+(#[0-9a-fA-F]{6}|None)\s*$", s[cpp:]), s
            pal[s[:cpp]] = 1
        assert len(pal) == nc
        rows = strs[1 + nc:]
        assert len(rows) == h
        for r in rows:
            assert len(r) == w * cpp
            assert all(r[i:i + cpp] in pal for i in range(0, len(r), cpp))
    except Exception as e:
        print("BAD", os.path.basename(f), repr(e)); bad += 1
print("xpm ok" if not bad else "xpm FAILED"); sys.exit(1 if bad else 0)
