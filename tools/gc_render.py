#!/usr/bin/python3.12
"""Renders the LMG Game Center animation: frames -> MP4 (dark backdrop, for watching) and WebM with a transparent background.
usage: gc_render.py OUTDIR [fps] [width] [height]  |  gc_render.py --still OUT.png T [w h]"""
import cairo, os, subprocess, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "config/includes.chroot_after_packages/usr/lib/lmg"))
import gc_anim as A

def frame(w, h, t, bg):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h); cr = cairo.Context(s); A.draw(cr, w, h, t, background=bg); return s

if sys.argv[1] == "--still":
    w, h = (int(sys.argv[4]), int(sys.argv[5])) if len(sys.argv) > 5 else (1280, 720)
    frame(w, h, float(sys.argv[3]), True).write_to_png(sys.argv[2]); sys.exit(0)
out = sys.argv[1]; fps = int(sys.argv[2]) if len(sys.argv) > 2 else 30
w = int(sys.argv[3]) if len(sys.argv) > 3 else 1280; h = int(sys.argv[4]) if len(sys.argv) > 4 else 720
os.makedirs(out, exist_ok=True); n = int(A.DURATION * fps)
for name, bg in (("frames_bg", True), ("frames_alpha", False)):
    d = os.path.join(out, name); os.makedirs(d, exist_ok=True)
    for i in range(n): frame(w, h, i / fps, bg).write_to_png(os.path.join(d, "%04d.png" % i))
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(fps), "-i", out + "/frames_bg/%04d.png", "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", out + "/lmg-game-center-intro.mp4"], check=True)
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(fps), "-i", out + "/frames_alpha/%04d.png", "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "0", "-crf", "24", out + "/lmg-game-center-intro-transparent.webm"], check=True)
