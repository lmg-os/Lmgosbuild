"""Clipboard history runs in the background (Win+V); its tray icon is moved out of sight."""
import subprocess


def _q(*a):
    return subprocess.run(["xfconf-query", "-c", "xfce4-panel"] + list(a), capture_output=True, text=True, timeout=10)


def migrate(ctx):
    for line in _q("-p", "/plugins", "-l", "-v").stdout.splitlines():
        f = line.split()
        if len(f) != 2 or f[1] != "systray":
            continue
        prop = f[0] + "/hidden-legacy-items"
        old = _q("-p", prop)
        items = [x for x in old.stdout.splitlines()[2:] if x] if old.returncode == 0 else []   # 2: header + blank line
        if "clipman" in items:
            continue
        cmd = ["-p", prop, "-n", "-a"]
        for x in items + ["clipman", "lmg-none"]:      # two or more values, so it is stored as a list
            cmd += ["-t", "string", "-s", x]
        _q(*cmd)
