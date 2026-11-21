#!/usr/bin/python3
"""lmg-tile: automatic tiling for the XFCE desktop (windows share the screen with gaps, like a tiling compositor).
  lmg-tile daemon     keep the windows of the current workspace tiled (started by LMG Customize / at sign-in)
  lmg-tile toggle     tiling on / off
  lmg-tile float      the focused window leaves / joins the tiling
  lmg-tile focus L|R|U|D    focus the neighbour window (Super+arrows)
  lmg-tile swap L|R|U|D     swap the focused window with its neighbour (Super+Shift+arrows)"""
import json, os, re, subprocess, sys, time

CONF = os.path.expanduser("~/.config/lmg/look/tile.json")
STATE = os.path.expanduser("~/.config/lmg/look/tile-float.json")
SKIP_TITLES = ("xfce4-panel", "xfdesktop", "Desktop", "LMG Sidebar", "lmg-sidebar", "plank")

def layout(n, area, kind="dwindle", gap_in=6, gap_out=10):
    """Rectangles (x, y, w, h) for n windows inside area=(x, y, w, h). Pure function."""
    if n <= 0: return []
    ax, ay, aw, ah = area
    x, y, w, h = ax + gap_out, ay + gap_out, max(1, aw - 2 * gap_out), max(1, ah - 2 * gap_out)
    if n == 1: return [(x, y, w, h)]
    g = gap_in; out = []
    if kind == "columns":
        cw = (w - g * (n - 1)) // n
        return [(x + i * (cw + g), y, cw, h) for i in range(n)]
    if kind == "rows":
        rh = (h - g * (n - 1)) // n
        return [(x, y + i * (rh + g), w, rh) for i in range(n)]
    cx, cy, cw, ch = x, y, w, h                         # dwindle: every window takes half of the room that is left (spiral)
    for i in range(n - 1):
        if cw >= ch:
            half = (cw - g) // 2; out.append((cx, cy, half, ch)); cx += half + g; cw -= half + g
        else:
            half = (ch - g) // 2; out.append((cx, cy, cw, half)); cy += half + g; ch -= half + g
    out.append((cx, cy, cw, ch))
    return out

def neighbour(rects, cur, d):
    """Index of the window next to rects[cur] in direction d (L R U D), or None. rects: list of (x, y, w, h)."""
    cx, cy = rects[cur][0] + rects[cur][2] / 2, rects[cur][1] + rects[cur][3] / 2; best = None; bd = 1e18
    for i, (x, y, w, h) in enumerate(rects):
        if i == cur: continue
        dx, dy = x + w / 2 - cx, y + h / 2 - cy
        ok = {"L": dx < 0 and abs(dx) >= abs(dy) * 0.5, "R": dx > 0 and abs(dx) >= abs(dy) * 0.5,
              "U": dy < 0 and abs(dy) >= abs(dx) * 0.5, "D": dy > 0 and abs(dy) >= abs(dx) * 0.5}[d]
        if ok and dx * dx + dy * dy < bd: best, bd = i, dx * dx + dy * dy
    return best

# ---------------- X plumbing (wmctrl / xprop) ----------------
def out(cmd):
    try: return subprocess.run(cmd, capture_output=True, text=True, timeout=5).stdout
    except Exception: return ""

def conf():
    try: c = json.load(open(CONF))
    except Exception: c = {}
    return {"enabled": bool(c.get("enabled")), "gaps_in": int(c.get("gaps_in", 6)), "gaps_out": int(c.get("gaps_out", 10)), "layout": c.get("layout", "dwindle"), "border": int(c.get("border", 2))}

def save_conf(c):
    os.makedirs(os.path.dirname(CONF), exist_ok=True); json.dump(c, open(CONF, "w"), indent=1)

def floats():
    try: return set(json.load(open(STATE)))
    except Exception: return set()

def save_floats(s):
    os.makedirs(os.path.dirname(STATE), exist_ok=True); json.dump(sorted(s), open(STATE, "w"))

def workarea():
    m = re.findall(r"\d+", out(["xprop", "-root", "_NET_WORKAREA"]))
    return tuple(int(v) for v in m[:4]) if len(m) >= 4 else None

def current_desktop():
    m = re.search(r"(\d+)", out(["xprop", "-root", "_NET_CURRENT_DESKTOP"]))
    return int(m.group(1)) if m else 0

_info = {}
def win_info(wid):
    """(tileable, frame extents) of a window, cached: only normal, resizable, non-fullscreen windows are tiled."""
    if wid in _info: return _info[wid]
    t = out(["xprop", "-id", wid, "_NET_WM_WINDOW_TYPE", "_NET_FRAME_EXTENTS", "WM_CLASS", "_NET_WM_STATE"])
    typ = re.search(r"_NET_WM_WINDOW_TYPE.*= (.*)", t); typ = typ.group(1) if typ else ""
    ok = (not typ or "_NORMAL" in typ) and not any(k in typ for k in ("DOCK", "DESKTOP", "DIALOG", "SPLASH", "UTILITY", "MENU", "TOOLBAR"))
    if "FULLSCREEN" in t: ok = False
    fe = re.search(r"_NET_FRAME_EXTENTS.*= (\d+), (\d+), (\d+), (\d+)", t)
    ext = tuple(int(v) for v in fe.groups()) if fe else (0, 0, 0, 0)       # left, right, top, bottom
    _info[wid] = (ok, ext)
    return _info[wid]

def windows():
    """[(id, x, y, w, h, title)] of the windows on the current workspace, in a stable order."""
    cd = current_desktop(); res = []
    for ln in out(["wmctrl", "-lG"]).splitlines():
        p = ln.split(None, 8)
        if len(p) < 8: continue
        wid, desk = p[0], int(p[1])
        title = p[8] if len(p) > 8 else ""
        if desk not in (cd, -1) or desk == -1: continue
        if any(title.startswith(s) for s in SKIP_TITLES): continue
        if not win_info(wid)[0]: continue
        res.append((wid, int(p[2]), int(p[3]), int(p[4]), int(p[5]), title))
    return res

def active_id():
    m = re.search(r"(0x[0-9a-f]+)", out(["xprop", "-root", "_NET_ACTIVE_WINDOW"]))
    return "0x%08x" % int(m.group(1), 16) if m else None

def tiled():
    f = floats()
    return sorted([w for w in windows() if w[0] not in f], key=lambda w: w[0])

def place(wid, rect, border):
    l, r, t, b = win_info(wid)[1]
    x, y, w, h = rect
    subprocess.run(["wmctrl", "-i", "-r", wid, "-b", "remove,maximized_vert,maximized_horz"], capture_output=True)
    subprocess.run(["wmctrl", "-i", "-r", wid, "-e", "0,%d,%d,%d,%d" % (x, y, max(80, w - l - r), max(60, h - t - b))], capture_output=True)

def retile(c=None):
    c = c or conf(); area = workarea()
    if not area: return 0
    ws = tiled(); rects = layout(len(ws), area, c["layout"], c["gaps_in"], c["gaps_out"])
    for w, r in zip(ws, rects):
        want = (r[0], r[1], r[2] - 0, r[3] - 0)
        cur = (w[1], w[2], w[3], w[4])
        l, rr, t, b = win_info(w[0])[1]
        if abs(cur[0] - want[0]) > 3 or abs(cur[1] - want[1]) > 3 or abs(cur[2] + l + rr - want[2]) > 4 or abs(cur[3] + t + b - want[3]) > 4:
            place(w[0], r, c["border"])
    return len(ws)

def daemon():
    last = None
    while True:
        c = conf()
        if not c["enabled"]: time.sleep(2); continue
        sig = (tuple(w[0] for w in tiled()), current_desktop(), json.dumps(c, sort_keys=True), workarea())
        if sig != last: retile(c); last = sig
        time.sleep(0.5)

def cmd_toggle():
    c = conf(); c["enabled"] = not c["enabled"]; save_conf(c)
    subprocess.run(["pkill", "-f", "lmg-tile daemon"])
    if c["enabled"]: subprocess.Popen(["lmg-tile", "daemon"], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.run(["notify-send", "-i", "lmg-customize", "LMG Tile", "ON" if c["enabled"] else "OFF"], capture_output=True)

def cmd_float():
    a = active_id(); f = floats()
    if not a: return
    f ^= {a}; save_floats(f)
    if a not in f: retile()

def cmd_dir(d, swap):
    ws = tiled(); a = active_id()
    ids = [w[0] for w in ws]
    if a not in ids: return
    rects = [(w[1], w[2], w[3], w[4]) for w in ws]; i = neighbour(rects, ids.index(a), d)
    if i is None: return
    if not swap: subprocess.run(["wmctrl", "-i", "-a", ids[i]]); return
    ra, rb = rects[ids.index(a)], rects[i]
    place(ids[i], ra, 0); place(a, rb, 0)

def main(argv):
    cmd = argv[1] if len(argv) > 1 else "retile"
    if cmd == "daemon": daemon()
    elif cmd == "autostart":
        if conf()["enabled"]: daemon()
    elif cmd == "toggle": cmd_toggle()
    elif cmd == "float": cmd_float()
    elif cmd in ("focus", "swap") and len(argv) > 2 and argv[2].upper() in "LRUD": cmd_dir(argv[2].upper(), cmd == "swap")
    elif cmd == "retile": retile()
    else: print(__doc__); return 2
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv))
