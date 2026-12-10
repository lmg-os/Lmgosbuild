"""Sidebar layout file (~/.config/lmg/sidebar.json): which widgets, in what order, on which side, how wide, and which ones float on the desktop.
Pure functions (no GTK) so they are tested. Anything unknown or out of range in the file is repaired, never trusted."""
import json, os

PATH = os.path.expanduser("~/.config/lmg/sidebar.json")
MIN_W, MAX_W, DEF_W = 280, 460, 300   # the header row (title + 3 buttons) needs ~275 px
DEFAULT_IDS = ["quick_apps", "cpu_graph", "ram_graph", "power"]

def default(): return {"version": 1, "side": "right", "width": DEF_W, "widgets": [{"id": i, "where": "bar"} for i in DEFAULT_IDS]}

def normalize(cfg, known):
    """known = set of valid widget ids. Returns a clean layout: valid side, width clamped, only known ids, each at most once, where in bar|desktop."""
    out = default() if not isinstance(cfg, dict) else {"version": 1, "side": cfg.get("side") if cfg.get("side") in ("left", "right") else "right", "width": DEF_W, "widgets": []}
    try: out["width"] = max(MIN_W, min(MAX_W, int(cfg.get("width", DEF_W)))) if isinstance(cfg, dict) else DEF_W
    except (TypeError, ValueError): out["width"] = DEF_W
    if not isinstance(cfg, dict) or not isinstance(cfg.get("widgets"), list): return out
    seen = set()
    for w in cfg["widgets"]:
        if not isinstance(w, dict) or w.get("id") not in known or w["id"] in seen: continue
        seen.add(w["id"]); e = {"id": w["id"], "where": "desktop" if w.get("where") == "desktop" else "bar"}
        if e["where"] == "desktop":
            for k in ("x", "y"):
                try: e[k] = max(-2000, min(10000, int(w.get(k, 80))))
                except (TypeError, ValueError): e[k] = 80
        out["widgets"].append(e)
    return out

def load(known, path=None):
    try: return normalize(json.load(open(path or PATH, encoding="utf-8")), known)
    except Exception: return normalize(None, known)

def save(cfg, known, path=None):
    path = path or PATH; os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"; json.dump(normalize(cfg, known), open(tmp, "w", encoding="utf-8"), indent=1); os.replace(tmp, path)

def ids(cfg, where=None): return [w["id"] for w in cfg["widgets"] if where is None or w["where"] == where]

def set_widget(cfg, wid, where):
    """where: 'bar' | 'desktop' | None (remove)."""
    cfg["widgets"] = [w for w in cfg["widgets"] if w["id"] != wid]
    if where: cfg["widgets"].append({"id": wid, "where": where} if where == "bar" else {"id": wid, "where": "desktop", "x": 80 + 30 * len(ids(cfg, "desktop")), "y": 120 + 30 * len(ids(cfg, "desktop"))})
    return cfg

def move(cfg, wid, delta):
    """Move a widget up/down among the widgets of the same place."""
    ws = cfg["widgets"]; same = [i for i, w in enumerate(ws) if w["where"] == next((x["where"] for x in ws if x["id"] == wid), None)]
    pos = next((k for k, i in enumerate(same) if ws[i]["id"] == wid), None)
    if pos is None: return cfg
    j = pos + delta
    if 0 <= j < len(same): a, b = same[pos], same[j]; ws[a], ws[b] = ws[b], ws[a]
    return cfg

def reorder(cfg, wid, target):
    """Drag and drop: put wid where target is (before it when coming from below, after it when coming from above), among widgets of the same place."""
    ws = cfg["widgets"]; a = next((i for i, w in enumerate(ws) if w["id"] == wid), None); b = next((i for i, w in enumerate(ws) if w["id"] == target), None)
    if a is None or b is None or a == b or ws[a]["where"] != ws[b]["where"]: return cfg
    w = ws.pop(a); ws.insert(b, w); return cfg

def place(cfg, wid, x, y):
    for w in cfg["widgets"]:
        if w["id"] == wid and w["where"] == "desktop": w["x"], w["y"] = int(x), int(y)
    return cfg

def geometry(side, width, screen_x, screen_w, y0, hgt, shown):
    """(x, y, w, h) of the sidebar for the side: shown = flush with the screen edge, hidden = completely outside (so nothing sticks out)."""
    if side == "left": return (screen_x if shown else screen_x - width, y0, width, hgt)
    return (screen_x + screen_w - width if shown else screen_x + screen_w, y0, width, hgt)
