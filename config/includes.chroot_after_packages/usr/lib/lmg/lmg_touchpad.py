#!/usr/bin/python3
"""LMG touchpad: settings (tap to click, natural scrolling, speed...) and 3-finger gestures.
  lmg-touchpad apply     set the touchpad options with xinput (sign-in and when changed in LMG Settings)
  lmg-touchpad daemon    watch the touchpad for 3-finger swipes (libinput debug-events); idle when nothing touches the pad
  lmg-touchpad do up|down|left|right   run the action of a swipe (for testing)"""
import json, os, re, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

CONF = os.path.expanduser("~/.config/lmg/settings.json")
DEFAULTS = {"tp_tap": True, "tp_natural": False, "tp_speed": 0.0, "tp_dwt": True, "tp_gestures": True, "tp_rightclick": "two"}

def settings():
    d = dict(DEFAULTS)
    try:
        with open(CONF) as f: d.update({k: v for k, v in json.load(f).items() if k in DEFAULTS})
    except Exception: pass
    try: d["tp_speed"] = max(-1.0, min(1.0, float(d["tp_speed"])))
    except Exception: d["tp_speed"] = 0.0
    return d

# ---------- xinput ----------
def touchpad_ids():
    try: out = subprocess.run(["xinput", "list", "--short"], capture_output=True, text=True, timeout=5).stdout
    except Exception: return []
    ids = []
    for ln in out.splitlines():
        m = re.search(r"id=(\d+)", ln)
        if not m or "slave" not in ln: continue
        try: props = subprocess.run(["xinput", "list-props", m.group(1)], capture_output=True, text=True, timeout=5).stdout
        except Exception: continue
        if "libinput Tapping Enabled" in props: ids.append(m.group(1))
    return ids

def apply():
    s = settings(); n = 0
    for i in touchpad_ids():
        def put(prop, *vals): subprocess.run(["xinput", "set-prop", i, prop] + [str(v) for v in vals], capture_output=True)
        put("libinput Tapping Enabled", int(s["tp_tap"]))
        put("libinput Natural Scrolling Enabled", int(s["tp_natural"]))
        put("libinput Accel Speed", s["tp_speed"])
        put("libinput Disable While Typing Enabled", int(s["tp_dwt"]))
        if s["tp_rightclick"] == "two": put("libinput Click Method Enabled", 0, 1)     # two-finger click = right click
        else: put("libinput Click Method Enabled", 1, 0)                                  # bottom-right corner
        n += 1
    return n

# ---------- gestures ----------
def classify(dx, dy, fingers):
    """(fingers, total dx, total dy) of a swipe -> 'up'/'down'/'left'/'right' or None. Only 3 fingers; needs a clear stroke."""
    if fingers != 3: return None
    ax, ay = abs(dx), abs(dy)
    if max(ax, ay) < 18: return None
    return ("right" if dx > 0 else "left") if ax > ay * 1.2 else ("down" if dy > 0 else "up") if ay > ax * 1.2 else None

SWIPE = re.compile(r"GESTURE_SWIPE_(BEGIN|UPDATE|END)\s+\S+\s+(\d+)(?:\s+(-?[\d.]+)/\s*(-?[\d.]+))?")

class Tracker:
    def __init__(self): self.dx = self.dy = 0.0; self.n = 0; self.on = False
    def feed(self, line):
        """Feed one libinput line; returns an action name when a swipe finished."""
        m = SWIPE.search(line)
        if not m: return None
        kind = m.group(1)
        if kind == "BEGIN": self.dx = self.dy = 0.0; self.n = int(m.group(2)); self.on = True; return None
        if kind == "UPDATE":
            if m.group(3) is not None and self.on: self.dx += float(m.group(3)); self.dy += float(m.group(4))
            return None
        self.on = False
        if "cancelled" in line: return None
        return classify(self.dx, self.dy, self.n)

def touchpad_event_nodes():
    try: txt = open("/proc/bus/input/devices").read()
    except Exception: return []
    out = []
    for blk in txt.split("\n\n"):
        if re.search(r'Name=".*(touchpad|trackpad|synaptics|elan|clickpad)', blk, re.I):
            m = re.search(r"event(\d+)", blk)
            if m: out.append("/dev/input/event" + m.group(1))
    return out

def daemon():
    nodes = touchpad_event_nodes()
    if not nodes: return 0
    tr = Tracker()
    cmd = ["libinput", "debug-events"]
    for n in nodes: cmd += ["--device", n]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
    last = 0
    for line in p.stdout:
        if "GESTURE_SWIPE" not in line: continue
        act = tr.feed(line)
        if act and time.time() - last > 0.5:
            last = time.time()
            if settings()["tp_gestures"]: do(act)
    return 0

# ---------- actions ----------
def sh(*a):
    try: return subprocess.run(list(a), capture_output=True, text=True, timeout=5).stdout
    except Exception: return ""

def work_area():
    """(x, y, w, h) of the current workspace's usable area (panel excluded)."""
    m = re.search(r"WORKAREA.*?=\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+)", sh("xprop", "-root", "_NET_WORKAREA"))
    if m: return tuple(int(v) for v in m.groups())
    w, h = sh("xdotool", "getdisplaygeometry").split() or ("1366", "768")
    return 0, 0, int(w), int(h)

def snap(side):
    x, y, w, h = work_area()
    half = w // 2
    sh("wmctrl", "-r", ":ACTIVE:", "-b", "remove,maximized_vert,maximized_horz")
    l = r = t = b = 0                                   # window frame: wmctrl sizes the inside, so take the frame off
    win = sh("xdotool", "getactivewindow").strip()
    m = re.search(r"=\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+)", sh("xprop", "-id", win, "_NET_FRAME_EXTENTS")) if win else None
    if m: l, r, t, b = (int(v) for v in m.groups())
    sh("wmctrl", "-r", ":ACTIVE:", "-e", "0,%d,%d,%d,%d" % (x if side == "left" else x + half, y, half - l - r, h - t - b))

def toggle_max():
    win = sh("xdotool", "getactivewindow").strip()
    state = sh("xprop", "-id", win, "_NET_WM_STATE") if win else ""
    if "MAXIMIZED_HORZ" in state: sh("wmctrl", "-r", ":ACTIVE:", "-b", "remove,maximized_vert,maximized_horz")
    else:
        sh("wmctrl", "-r", ":ACTIVE:", "-b", "add,maximized_vert,maximized_horz")

def do(act):
    if act == "up": subprocess.Popen(["python3", os.path.join(os.path.dirname(os.path.abspath(__file__)), "lmg_overview.py")], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    elif act in ("left", "right"): snap(act)
    elif act == "down": toggle_max()

def main(argv):
    a = argv[1] if len(argv) > 1 else "apply"
    if a == "apply": apply(); return 0
    if a == "daemon": return daemon()
    if a == "do" and len(argv) > 2: do(argv[2]); return 0
    return 2

if __name__ == "__main__": sys.exit(main(sys.argv))
