#!/usr/bin/python3.12
"""Pre-renders the Game Center animations into JPEG frames (run by a developer, NOT on the user's computer).
On a slow computer (Celeron) drawing them live takes 100+ ms per frame; showing a pre-rendered JPEG takes a few ms.
usage: gen_gc_frames.py OUTDIR      -> OUTDIR/launch/0000.jpg ... and OUTDIR/intro/0000.jpg ..."""
import os, subprocess, sys, cairo
LIB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "config", "includes.chroot_after_packages", "usr", "lib", "lmg")
sys.path.insert(0, LIB)
os.environ.setdefault("LMG_GC_DIR", os.path.join(LIB, "..", "..", "share", "lmg", "game-center"))
import gc_anim

WORDS = ["TURBO", "BOOST", "CPU UNLOCKED", "GPU BOOST", "RAM CLEANED", "READY"]
JOBS = {"launch": (720, 405, 20, 5.0, lambda c, w, h, t: gc_anim.draw_launch(c, w, h, t, "GAME", False, None, WORDS, [])),
        "intro": (960, 540, 20, gc_anim.DURATION + 0.3, lambda c, w, h, t: gc_anim.draw(c, w, h, t, True, None))}
out = sys.argv[1]
for name, (w, h, fps, dur, fn) in JOBS.items():
    d = os.path.join(out, name); os.makedirs(d, exist_ok=True)
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h); c = cairo.Context(s)
    n = int(dur * fps)
    for i in range(n):
        c.set_operator(cairo.OPERATOR_SOURCE); c.set_source_rgb(0.0, 0.01, 0.05 if name == "launch" else 0.09); c.paint(); c.set_operator(cairo.OPERATOR_OVER)
        fn(c, w, h, i / fps); p = os.path.join(d, "%04d.png" % i); s.write_to_png(p)
    subprocess.run("mogrify -format jpg -quality 80 -sampling-factor 4:2:0 %s/*.png && rm %s/*.png" % (d, d), shell=True, check=True)
    print(name, n, "frames,", sum(os.path.getsize(os.path.join(d, f)) for f in os.listdir(d)) // 1024, "KB")
