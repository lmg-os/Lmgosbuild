#!/usr/bin/python3.12
"""Renders the LMG Game Center animation: frames -> MP4 (dark backdrop, for watching) and WebM with a transparent background.
usage: gc_render.py OUTDIR [fps] [width] [height]  |  gc_render.py --still OUT.png T [w h]"""
import cairo, os, subprocess, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "config/includes.chroot_after_packages/usr/lib/lmg"))
import gc_anim as A

def frame(w, h, t, bg):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h); cr = cairo.Context(s); A.draw(cr, w, h, t, background=bg); return s

def _video(frames_fn, dur, name, out, fps, w, h, alpha=False):
    d = os.path.join(out, name); os.makedirs(d, exist_ok=True)
    for i in range(int(dur * fps)):
        s = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h); frames_fn(cairo.Context(s), i / fps); s.write_to_png(os.path.join(d, "%04d.png" % i))
    if alpha: subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(fps), "-i", d + "/%04d.png", "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "0", "-crf", "24", os.path.join(out, name + ".webm")], check=True)
    else: subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(fps), "-i", d + "/%04d.png", "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", os.path.join(out, name + ".mp4")], check=True)

if sys.argv[1] == "--extra":   # --extra OUTDIR [fps w h]: launch animation + intro with the "app still loading" hold
    out = sys.argv[2]; fps = int(sys.argv[3]) if len(sys.argv) > 3 else 30
    w = int(sys.argv[4]) if len(sys.argv) > 4 else 1280; h = int(sys.argv[5]) if len(sys.argv) > 5 else 720
    os.makedirs(out, exist_ok=True)
    _video(lambda cr, t: A.draw_launch(cr, w, h, t, "CYBER RACE", True, fade_out=A.LAUNCH_DURATION - 0.5), A.LAUNCH_DURATION, "lmg-game-launch", out, fps, w, h)
    _video(lambda cr, t: A.draw_launch(cr, w, h, t, "CYBER RACE", False, fade_out=A.LAUNCH_DURATION - 0.5), A.LAUNCH_DURATION, "lmg-game-launch-transparent", out, fps, w, h, True)
    _video(lambda cr, t: A.draw(cr, w, h, t, background=True), A.DURATION + 3.0, "lmg-game-center-intro-hold", out, fps, w, h)
    sys.exit(0)
if sys.argv[1] == "--launch-still":
    w, h = 1280, 720; s = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h); A.draw_launch(cairo.Context(s), w, h, float(sys.argv[3]), "CYBER RACE", True); s.write_to_png(sys.argv[2]); sys.exit(0)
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
