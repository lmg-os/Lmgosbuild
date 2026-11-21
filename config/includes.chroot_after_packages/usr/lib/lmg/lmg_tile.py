#!/usr/bin/python3
"""lmg-tile: automatic tiling for the XFCE desktop (windows share the screen with gaps, like a tiling compositor).
  lmg-tile daemon     keep the windows of the current workspace tiled (started by LMG Customize / at sign-in)
  lmg-tile toggle     tiling on / off
  lmg-tile float      the focused window leaves / joins the tiling
  lmg-tile focus L|R|U|D    focus the neighbour window (Super+arrows)
  lmg-tile swap L|R|U|D     swap the focused window with its neighbour (Super+Shift+arrows)\n  lmg-tile resize L|R|U|D   move the divider next to the focused window (Super+Ctrl+arrows)"""
import json, os, re, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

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

TREES = {}          # workspace -> tree root
ASSIGNED = {}       # window -> rect it was given
SEEN = {}           # window -> (geometry, polls it has stayed the same): detects a finished drag
MISS = {}           # window -> times the window refused the size (minimum size): then we stop pushing it

def geom_rect(w):
    l, r, t, b = win_info(w[0])[1]
    return (w[1], w[2], w[3] + l + r, w[4] + t + b)

def fits(w, want):
    cur = geom_rect(w)
    return abs(cur[0] - want[0]) <= 6 and abs(cur[1] - want[1]) <= 6 and abs(cur[2] - want[2]) <= 6 and abs(cur[3] - want[3]) <= 6

def mouse_xy():
    m = re.search(r"x:(\d+) y:(\d+)", out(["xdotool", "getmouselocation"]))
    return (int(m.group(1)), int(m.group(2))) if m else (0, 0)

def retile_tree(c, ws, desk, area, learn=True):
    """Dynamic (Hyprland-like) layout of one workspace: sync the tree with the windows, notice drags, then place."""
    import tile_tree as TT
    g = c["gaps_in"]; inner = (area[0] + c["gaps_out"], area[1] + c["gaps_out"], max(1, area[2] - 2 * c["gaps_out"]), max(1, area[3] - 2 * c["gaps_out"]))
    root = TREES.get(desk); ids = [w[0] for w in ws]; by = {w[0]: w for w in ws}
    for gone in [x for x in TT.leaves(root) if x not in ids]: root = TT.remove(root, gone); ASSIGNED.pop(gone, None)
    act = active_id()
    for new in ids:
        if new not in TT.leaves(root): root = TT.insert(root, new, act if act in TT.leaves(root) else None, inner, g)
    if learn and root is not None:
        rs = TT.rects(root, inner, g)
        for wid in ids:                                  # did the user drag / resize a tiled window and let go?
            if wid not in ASSIGNED or wid not in rs: continue
            cur = geom_rect(by[wid]); want = ASSIGNED[wid]
            if fits(by[wid], want): SEEN.pop(wid, None); continue
            k = SEEN.get(wid)
            if k and k[0] == cur: SEEN[wid] = (cur, k[1] + 1)
            else: SEEN[wid] = (cur, 0); continue
            if SEEN[wid][1] < 2: continue
            SEEN.pop(wid, None)
            if abs(cur[2] - want[2]) <= 8 and abs(cur[3] - want[3]) <= 8:           # moved: drop onto another window = swap
                mx, my = mouse_xy(); other = TT.window_at(rs, mx, my, skip=wid)
                if other: TT.swap(root, wid, other)
            elif TT.fit_ratio(root, wid, inner, g, cur): pass                       # resized: the divider follows
            ASSIGNED.pop(wid, None); MISS.pop(wid, None)
    TREES[desk] = root
    rs = TT.rects(root, inner, g) if root is not None else {}
    for wid, r in rs.items():
        if fits(by[wid], r): ASSIGNED[wid] = r; continue
        if ASSIGNED.get(wid) == r and MISS.get(wid, 0) >= 3: continue                # window has a minimum size, leave it
        MISS[wid] = MISS.get(wid, 0) + 1 if ASSIGNED.get(wid) == r else 0
        ASSIGNED[wid] = r; place(wid, r, c["border"])
    return len(rs)

def retile(c=None):
    c = c or conf(); area = workarea()
    if not area: return 0
    ws = tiled()
    if c["layout"] == "dwindle": return retile_tree(c, ws, current_desktop(), area, learn=False)
    rects = layout(len(ws), area, c["layout"], c["gaps_in"], c["gaps_out"])
    for w, r in zip(ws, rects):
        if not fits(w, r): place(w[0], r, c["border"])
    return len(ws)

def daemon():
    sig0 = None
    while True:
        c = conf()
        if not c["enabled"]: time.sleep(2); continue
        ws = tiled(); area = workarea()
        if not area: time.sleep(1); continue
        if c["layout"] == "dwindle": process_cmds(c, ws, current_desktop(), area); retile_tree(c, ws, current_desktop(), area)
        else:
            sig = (tuple(w[0] for w in ws), json.dumps(c, sort_keys=True), area)
            if sig != sig0: retile(c); sig0 = sig
        time.sleep(0.25)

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
    if conf()["layout"] == "dwindle": queue("swap " + d); return
    ra, rb = rects[ids.index(a)], rects[i]
    place(ids[i], ra, 0); place(a, rb, 0)

CMDQ = os.path.expanduser("~/.config/lmg/look/tile-cmd")

def queue(line):
    os.makedirs(os.path.dirname(CMDQ), exist_ok=True)
    with open(CMDQ, "a") as f: f.write(line + "\n")

def process_cmds(c, ws, desk, area):
    """Commands typed by the shortcuts (resize / swap) reach the running daemon through a small queue file."""
    import tile_tree as TT
    try: lines = open(CMDQ).read().split("\n"); os.remove(CMDQ)
    except Exception: return
    root = TREES.get(desk); a = active_id()
    if root is None or a is None: return
    g = c["gaps_in"]; inner = (area[0] + c["gaps_out"], area[1] + c["gaps_out"], max(1, area[2] - 2 * c["gaps_out"]), max(1, area[3] - 2 * c["gaps_out"]))
    for ln in lines:
        p = ln.split()
        if len(p) != 2 or p[1] not in ("L", "R", "U", "D"): continue
        if p[0] == "resize": TT.move_divider(root, a, p[1])
        elif p[0] == "swap":
            rs = TT.rects(root, inner, g); ids = list(rs); i = neighbour([rs[w] for w in ids], ids.index(a), p[1]) if a in rs else None
            if i is not None: TT.swap(root, a, ids[i])

def cmd_resize(d): queue("resize " + d)

def main(argv):
    cmd = argv[1] if len(argv) > 1 else "retile"
    if cmd == "daemon": daemon()
    elif cmd == "autostart":
        if conf()["enabled"]: daemon()
    elif cmd == "toggle": cmd_toggle()
    elif cmd == "float": cmd_float()
    elif cmd in ("focus", "swap") and len(argv) > 2 and argv[2].upper() in "LRUD": cmd_dir(argv[2].upper(), cmd == "swap")
    elif cmd == "resize" and len(argv) > 2 and argv[2].upper() in "LRUD": cmd_resize(argv[2].upper())
    elif cmd == "retile": retile()
    else: print(__doc__); return 2
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv))
