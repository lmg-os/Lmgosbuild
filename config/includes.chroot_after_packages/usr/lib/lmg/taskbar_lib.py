"""Taskbar options (shared by Settings and LMG Customize): window buttons, clock, which items show, auto-hide.
plan(cfg) is a pure function (tested) that returns the xfce4-panel settings; apply(cfg) writes them and restarts the panel only when the item list changed."""
import subprocess

DEFAULT = {"labels": False, "grouping": "never", "all_workspaces": False, "clock24": True, "clock_date": True, "clock_seconds": False,
           "launchers": True, "tray": True, "volume": True, "battery": True, "keyboard": True, "netspeed": True, "autohide": "never"}
# plugin ids of the default panel (see skel xfce4-panel.xml); the order is the order on the panel
ORDER = [1, 2, 3, 4, 5, 6, 7, 8, 9, 16, 10, 11, 15, 12]
GROUP = {"launchers": {2, 3, 4, 5}, "tray": {9}, "volume": {10}, "battery": {11}, "keyboard": set(), "netspeed": {16}}
TASKLIST, CLOCK = 7, 12
GROUPING = {"never": 0, "always": 1, "auto": 2}
AUTOHIDE = {"never": 0, "smart": 1, "always": 2}

def normalize(cfg):
    out = dict(DEFAULT)
    if isinstance(cfg, dict):
        for k, d in DEFAULT.items():
            v = cfg.get(k, d)
            if isinstance(d, bool): out[k] = bool(v) if isinstance(v, (bool, int)) else d
            elif k == "grouping": out[k] = v if v in GROUPING else d
            elif k == "autohide": out[k] = v if v in AUTOHIDE else d
    return out

def plugin_ids(cfg):
    hidden = set()
    for k, ids in GROUP.items():
        if not cfg[k]: hidden |= ids
    return [i for i in ORDER if i not in hidden]

def clock_formats(cfg):
    tf = ("%H:%M" if cfg["clock24"] else "%I:%M") + (":%S" if cfg["clock_seconds"] else "") + ("" if cfg["clock24"] else " %p")
    return tf, "%d %b"

def plan(cfg):
    """[(property, type, value)] in channel xfce4-panel."""
    c = normalize(cfg); tl = "/plugins/plugin-%d/" % TASKLIST; ck = "/plugins/plugin-%d/" % CLOCK
    return [(tl + "show-labels", "bool", c["labels"]), (tl + "grouping", "uint", GROUPING[c["grouping"]]), (tl + "include-all-workspaces", "bool", c["all_workspaces"]),
            (ck + "digital-layout", "uint", 3 if c["clock_date"] else 1)]

def _run(a):
    try: return subprocess.run(a, capture_output=True, text=True, timeout=15).returncode == 0
    except Exception: return False

def apply(cfg, old=None):
    c = normalize(cfg); changed_ids = plugin_ids(c) != plugin_ids(normalize(old)) if old is not None else True
    for prop, typ, val in plan(c):
        v = ("true" if val else "false") if typ == "bool" else str(val)
        _run(["xfconf-query", "-c", "xfce4-panel", "-p", prop, "-n", "-t", typ, "-s", v]); _run(["xfconf-query", "-c", "xfce4-panel", "-p", prop, "-s", v])
    if changed_ids:
        args = ["xfconf-query", "-c", "xfce4-panel", "-p", "/panels/panel-1/plugin-ids", "-n", "-a"]
        for i in plugin_ids(c): args += ["-t", "int", "-s", str(i)]
        _run(["xfconf-query", "-c", "xfce4-panel", "-p", "/panels/panel-1/plugin-ids", "-r"]); _run(args); _run(["xfce4-panel", "-r"])
    return True
