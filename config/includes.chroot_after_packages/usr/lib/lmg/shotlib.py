"""Screenshot helpers without GTK (so they can be tested): where to save, file names, window rectangles, settings."""
import json, os, re, subprocess, time

CONF = os.path.expanduser("~/.config/lmg/settings.json")
DEFAULTS = {"shot_dir": "", "shot_format": "png", "shot_mode": "full", "shot_delay": 0, "shot_clipboard": True, "shot_notify": True}

def settings():
    d = dict(DEFAULTS)
    try:
        with open(CONF) as f: d.update({k: v for k, v in json.load(f).items() if k in DEFAULTS})
    except Exception: pass
    if d["shot_format"] not in ("png", "jpg"): d["shot_format"] = "png"
    if d["shot_mode"] not in ("full", "region", "window"): d["shot_mode"] = "full"
    try: d["shot_delay"] = max(0, min(30, int(d["shot_delay"])))
    except Exception: d["shot_delay"] = 0
    return d

def pictures_dir():
    """~/Pictures (or what xdg-user-dirs says; it may be translated)."""
    try:
        out = subprocess.run(["xdg-user-dir", "PICTURES"], capture_output=True, text=True, timeout=3).stdout.strip()
        if out and out != os.path.expanduser("~"): return out
    except Exception: pass
    return os.path.expanduser("~/Pictures")

def target_dir(s):
    d = os.path.expanduser(s.get("shot_dir") or "") or pictures_dir()
    return d

def unique_path(folder, fmt, now=None):
    """LMG Screenshot 2026-11-20 12-30-05.png; adds -2, -3... when taken twice in the same second."""
    stamp = time.strftime("%Y-%m-%d %H-%M-%S", now or time.localtime())
    base = "LMG Screenshot " + stamp; p = os.path.join(folder, base + "." + fmt); n = 2
    while os.path.exists(p): p = os.path.join(folder, "%s-%d.%s" % (base, n, fmt)); n += 1
    return p

def parse_geometry(text):
    """Output of `xdotool getwindowgeometry --shell` -> (x, y, w, h) or None."""
    v = dict(re.findall(r"^(X|Y|WIDTH|HEIGHT)=(-?\d+)", text, re.M))
    try: return int(v["X"]), int(v["Y"]), int(v["WIDTH"]), int(v["HEIGHT"])
    except Exception: return None

def parse_extents(text):
    """_NET_FRAME_EXTENTS(CARDINAL) = left, right, top, bottom -> tuple or (0, 0, 0, 0)."""
    m = re.search(r"=\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+)", text or "")
    return tuple(int(x) for x in m.groups()) if m else (0, 0, 0, 0)

def clamp(rect, W, H):
    """Keep the rectangle inside the screen; None when nothing is left."""
    x, y, w, h = rect
    x2, y2 = min(W, x + w), min(H, y + h); x, y = max(0, x), max(0, y)
    return (x, y, x2 - x, y2 - y) if x2 - x > 1 and y2 - y > 1 else None

def active_window_rect(W, H):
    """Rectangle of the window in front, with its title bar and border; None if there is none (desktop, no xdotool)."""
    try:
        wid = subprocess.run(["xdotool", "getactivewindow"], capture_output=True, text=True, timeout=3).stdout.strip()
        if not wid: return None
        g = parse_geometry(subprocess.run(["xdotool", "getwindowgeometry", "--shell", wid], capture_output=True, text=True, timeout=3).stdout)
        if not g: return None
        l, r, t, b = parse_extents(subprocess.run(["xprop", "-id", wid, "_NET_FRAME_EXTENTS"], capture_output=True, text=True, timeout=3).stdout)
        x, y, w, h = g
        return clamp((x - l, y - t, w + l + r, h + t + b), W, H)
    except Exception: return None
