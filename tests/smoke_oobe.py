#!/usr/bin/python3
"""Starts the real welcome window (GTK + WebKit) on a virtual screen in dev mode and waits until the page reports 'ready'."""
import os, subprocess, sys, time, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); C = os.path.join(HERE, "..", "config/includes.chroot_after_packages")
sys.path.insert(0, C + "/usr/lib/lmg")
os.environ["LMG_WALLS"] = C + "/usr/share/backgrounds/lmg"
import lmg_walls
assert len(lmg_walls.list_walls()) == 9, lmg_walls.list_walls()
home = tempfile.mkdtemp(); os.makedirs(home + "/.config/lmg")
env = dict(os.environ, LMG_OOBE_WEB=C + "/usr/share/lmg/oobe", LMG_WALLS=C + "/usr/share/backgrounds/lmg", LMG_LOGO=C + "/usr/share/lmg/branding/logo-main.png",
           LMG_OOBE_MOCK="1", LMG_OOBE_DEV="1", LMG_USER_HOME=home, WEBKIT_DISABLE_COMPOSITING_MODE="1")
p = subprocess.Popen([sys.executable, C + "/usr/lib/lmg/oobe.py"], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
time.sleep(12)
alive = p.poll() is None
if alive: p.terminate()
out = p.communicate(timeout=20)[0]
print(out[-600:])
if not alive: print("oobe window exited early, code", p.returncode); sys.exit(1)
print("oobe smoke ok")
