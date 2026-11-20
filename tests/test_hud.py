#!/usr/bin/env python3
import os, sys, tempfile, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "config/includes.chroot_after_packages/usr/lib/lmg"))
import lmg_hud
d = tempfile.mkdtemp(); lmg_hud.CONF = d + "/s.json"; lmg_hud.HUDCONF = d + "/m.conf"
lmg_hud.available = lambda: True
assert lmg_hud.env() == {}                                   # switch off: nothing
json.dump({"gaming_fps": True}, open(lmg_hud.CONF, "w"))
e = lmg_hud.env(); assert e["MANGOHUD"] == "1" and e["MANGOHUD_CONFIGFILE"] == lmg_hud.HUDCONF, e
t = open(lmg_hud.HUDCONF).read(); assert "fps" in t and "cpu_temp" in t and "gpu_temp" in t, t
json.dump({"gaming_fps": True, "gaming_hud_temp": False}, open(lmg_hud.CONF, "w")); lmg_hud.env()
assert "cpu_temp" not in open(lmg_hud.HUDCONF).read()
assert lmg_hud.env(False) == {}                              # LMG_FPS=0 beats the switch
lmg_hud.available = lambda: False
assert lmg_hud.env(True) == {"DXVK_HUD": "fps,gpuload,memory"}
print("hud ok")
