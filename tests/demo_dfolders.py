#!/usr/bin/python3
"""Runs the REAL desktop layer on a real X display (Xvfb + openbox + picom), drives it with xdotool like a user would,
checks the result and leaves screenshots (the video is recorded by the workflow around this script)."""
import json, os, shutil, subprocess, sys, time
OUT = sys.argv[1] if len(sys.argv) > 1 else "out"; os.makedirs(OUT, exist_ok=True)
H = os.environ["HOME"]; DESK = H + "/Desktop"; ST = H + "/.config/lmg/desktop-folders.json"
REPO = os.getcwd(); C = REPO + "/config/includes.chroot_after_packages"
CW, CH, ICON, MX, MY = 104, 108, 48, 14, 14
def sh(*a, **k): return subprocess.run(a, **k)
def xd(*a): subprocess.run(["xdotool", *map(str, a)])
def shot(n): sh("import", "-window", "root", "%s/%s.png" % (OUT, n))
def cell(c, r): return MX + c * CW + CW // 2, MY + r * CH + ICON // 2 + 12
def state(): return json.load(open(ST))
def say(s): print("DEMO:", s, flush=True)
def drag(a, b, steps=18, hold=0.25):
    xd("mousemove", *a); time.sleep(0.2); xd("mousedown", 1); time.sleep(0.15)
    for i in range(1, steps + 1):
        xd("mousemove", int(a[0] + (b[0] - a[0]) * i / steps), int(a[1] + (b[1] - a[1]) * i / steps)); time.sleep(0.03)
    time.sleep(hold); xd("mouseup", 1); time.sleep(0.8)

# --- a realistic desktop
os.makedirs(DESK, exist_ok=True)
for f in os.listdir(C + "/usr/share/lmg/desktop-items"): shutil.copy(C + "/usr/share/lmg/desktop-items/" + f, DESK)
fake = {"Firefox": "web-browser", "Terminal": "utilities-terminal", "Files": "system-file-manager", "Notes": "accessories-text-editor", "Calendar": "x-office-calendar", "Camera": "camera-photo"}
games = ["Chess", "Cards", "Puzzle", "Racing", "Sudoku", "Mines", "Snake", "Pong", "Tetris", "Maze", "Quiz", "Pinball", "Darts", "Bingo"]
gicons = ["applications-games", "input-gaming", "preferences-desktop-theme", "applications-graphics", "applications-science", "applications-engineering", "emblem-favorite", "weather-clear", "face-smile", "emblem-system", "help-about", "media-playback-start", "starred", "folder"]
for n, ic in fake.items(): open("%s/%s.desktop" % (DESK, n), "w").write("[Desktop Entry]\nType=Application\nName=%s\nExec=true\nIcon=%s\n" % (n, ic))
for n, ic in zip(games, gicons): open("%s/G-%s.desktop" % (DESK, n), "w").write("[Desktop Entry]\nType=Application\nName=%s\nExec=true\nIcon=%s\n" % (n, ic))
os.makedirs(os.path.dirname(ST), exist_ok=True)
json.dump({"v": 1, "folders": {"games": {"name": "Games", "items": ["G-%s.desktop" % n for n in games]}}, "pos": {}, "seeded": []}, open(ST, "w"))

sh("xfconf-query", "-c", "xfce4-desktop", "-p", "/desktop-icons/style", "-n", "-t", "int", "-s", "0")
sh("feh", "--bg-fill", C + "/usr/share/backgrounds/lmg/lmg-mountain.jpg")
env = dict(os.environ, LMG_DESKTOP_DIR=DESK)
layer = subprocess.Popen([sys.executable, C + "/usr/lib/lmg/desktop_layer.py"], env=env)
time.sleep(4); shot("01-desktop")
# what broke on the laptop: a click on empty desktop (xfdesktop) must not bring it over our icons
def stack():
    out = subprocess.run(["xprop", "-root", "_NET_CLIENT_LIST_STACKING"], capture_output=True, text=True).stdout
    return [int(x, 16) for x in out.split("#")[-1].replace(",", " ").split()] if "#" in out else []
def wins(name):
    r = subprocess.run(["xdotool", "search", "--name" if name == "LMG Desktop" else "--class", name], capture_output=True, text=True).stdout.split()
    return [int(x) for x in r]
for _ in range(4): xd("mousemove", 700, 620); time.sleep(0.2); xd("click", 1); time.sleep(0.4)
shot("01b-after-click-on-desktop"); st = stack(); ours = [w for w in wins("LMG Desktop") if w in st]; xfd = [w for w in wins("xfdesktop") if w in st]
say("stacking %s ours=%s xfdesktop=%s" % (st, ours, xfd))
if ours and xfd: assert st.index(ours[0]) > max(st.index(w) for w in xfd), "our icons went under xfdesktop"
s = state(); say("folders: %s" % list(s["folders"])); assert set(s["folders"]) == {"games", "lmg-apps", "minesword-apps"}, s["folders"]
pos = {k: tuple(v) for k, v in s["pos"].items()}

# 1. one app on the middle of another -> a new folder
a, b = pos["a:Firefox.desktop"], pos["a:Terminal.desktop"]; say("Firefox onto Terminal")
drag(cell(*a), cell(*b)); shot("02-merged")
s = state(); new = [k for k in s["folders"] if k.startswith("user")]; assert new, "no folder was made"
assert sorted(s["folders"][new[0]]["items"]) == ["Firefox.desktop", "Terminal.desktop"], s["folders"][new[0]]
# 2. an app dropped near the corner of another cell only moves
c = pos["a:Files.desktop"]; free = (9, 4); say("Files to an empty cell")
drag(cell(*c), (cell(*free)[0] + 30, cell(*free)[1] - 20)); shot("03-moved")
s = state(); assert tuple(s["pos"]["a:Files.desktop"]) == free, s["pos"]["a:Files.desktop"]
assert s["folders"][new[0]]["items"] and "Files.desktop" not in sum([f["items"] for f in s["folders"].values()], [])
# 3. a third app into the folder we made
say("Notes into the new folder"); drag(cell(*s["pos"]["a:Notes.desktop"]), cell(*s["pos"]["f:" + new[0]])); s = state()
assert "Notes.desktop" in s["folders"][new[0]]["items"]
# 4. open the folder with the most apps, scroll it, close it
gp = cell(*s["pos"]["f:games"]); say("open Games"); xd("mousemove", *gp); time.sleep(0.3); xd("click", 1)
time.sleep(0.12); shot("04-opening"); time.sleep(0.7); shot("05-open")
xd("mousemove", 640, 330); time.sleep(0.2)
for _ in range(4): xd("click", 5); time.sleep(0.25)
time.sleep(0.6); shot("06-scrolled")
for _ in range(4): xd("click", 4); time.sleep(0.15)
time.sleep(0.4); xd("key", "Escape"); time.sleep(0.2); shot("07-closing"); time.sleep(0.7); shot("08-closed")
# 5. open LMG Apps and take one app out onto the desktop
lp = cell(*s["pos"]["f:lmg-apps"]); say("open LMG Apps"); xd("mousemove", *lp); time.sleep(0.3); xd("click", 1); time.sleep(1.0); shot("09-lmg-apps")
n = len(s["folders"]["lmg-apps"]["items"]); rows = -(-n // 4); vis = min(rows, 3); pw = 4 * 124 + 60; ph = 84 + vis * 128 + 24
px, py = (1280 - pw) / 2, (720 - ph) / 2 - 10
item = (int(px + 30 + 124 / 2), int(py + 84 + 44)); say("take the first app out")
drag(item, (1120, 150), steps=24); time.sleep(0.8); shot("10-taken-out")
s = state(); assert "a:LMG-Connector.desktop" in s["pos"] or any(k.startswith("a:LMG-") for k in s["pos"]), "app not taken out"
time.sleep(1.5); shot("11-final")
layer.terminate(); say("ALL GOOD"); print("dfolders demo ok")
