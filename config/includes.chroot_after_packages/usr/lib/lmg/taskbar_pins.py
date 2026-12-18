"""The four apps pinned to the taskbar (plugins 2-5: Firefox, Files, Settings, Terminal) can be replaced by any installed app."""
import glob, os, re, shutil, subprocess
SLOTS = (2, 3, 4, 5)
BASE = os.path.expanduser("~/.config/xfce4/panel")

def slot_file(n):
    fs = sorted(glob.glob("%s/launcher-%d/*.desktop" % (BASE, n)))
    return fs[0] if fs else None

def slot_name(n):
    f = slot_file(n)
    if not f: return "?"
    try:
        for ln in open(f, encoding="utf-8", errors="replace"):
            if ln.startswith("Name="): return ln[5:].strip()
    except Exception: pass
    return os.path.basename(f)

def set_slot(n, src, restart=True):
    """Replace the app of slot n with the .desktop file `src` (a copy is made, so it keeps working if the original moves)."""
    d = "%s/launcher-%d" % (BASE, n); os.makedirs(d, exist_ok=True)
    name = "lmg-pin-%d-%s" % (n, re.sub(r"[^A-Za-z0-9_.-]", "_", os.path.basename(src)))
    for old in glob.glob(d + "/*.desktop"): os.remove(old)
    shutil.copy(src, os.path.join(d, name))
    subprocess.run(["xfconf-query", "-c", "xfce4-panel", "-p", "/plugins/plugin-%d/items" % n, "-n", "-a", "-t", "string", "-s", name], capture_output=True)
    if restart: subprocess.Popen(["xfce4-panel", "-r"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    return name
