#!/usr/bin/env python3
import os, sys, tempfile, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "config/includes.chroot_after_packages/usr/lib/lmg"))
import shotlib
d = tempfile.mkdtemp(); now = time.strptime("2026-11-20 12:30:05", "%Y-%m-%d %H:%M:%S")
p = shotlib.unique_path(d, "png", now); assert p.endswith("LMG Screenshot 2026-11-20 12-30-05.png"), p
open(p, "w").close(); p2 = shotlib.unique_path(d, "png", now); assert p2.endswith("-2.png"), p2
open(p2, "w").close(); assert shotlib.unique_path(d, "jpg", now).endswith("12-30-05.jpg")
assert shotlib.parse_geometry("WINDOW=1\nX=100\nY=50\nWIDTH=800\nHEIGHT=600\nSCREEN=0\n") == (100, 50, 800, 600)
assert shotlib.parse_geometry("nothing") is None
assert shotlib.parse_extents("_NET_FRAME_EXTENTS(CARDINAL) = 5, 5, 29, 5") == (5, 5, 29, 5)
assert shotlib.parse_extents("") == (0, 0, 0, 0)
assert shotlib.clamp((-10, -10, 100, 100), 1920, 1080) == (0, 0, 90, 90)
assert shotlib.clamp((1900, 1000, 100, 100), 1920, 1080) == (1900, 1000, 20, 80)
assert shotlib.clamp((3000, 0, 10, 10), 1920, 1080) is None
shotlib.CONF = d + "/none.json"; s = shotlib.settings(); assert s["shot_format"] == "png" and s["shot_mode"] == "full" and s["shot_delay"] == 0
import json; json.dump({"shot_format": "bmp", "shot_mode": "x", "shot_delay": 999, "shot_dir": "~/x"}, open(d + "/s.json", "w")); shotlib.CONF = d + "/s.json"
s = shotlib.settings(); assert s["shot_format"] == "png" and s["shot_mode"] == "full" and s["shot_delay"] == 30, s
assert shotlib.target_dir(s) == os.path.expanduser("~/x")
print("shot ok")
