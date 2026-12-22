"""LMG OS 2.1: the two language icons (keyboard layout + system language) leave the taskbar - language lives in LMG Settings - and one Quick Settings icon takes their place."""
import os, shutil, subprocess

def migrate(ctx):
    home = os.path.expanduser("~")
    d = os.path.join(home, ".config", "xfce4", "panel", "launcher-15")
    if not os.path.isdir(d): return
    entry = "[Desktop Entry]\nVersion=1.0\nType=Application\nName=Quick Settings\nName[fa]=تنظیمات سریع\nExec=lmg-quick-settings\nIcon=lmg-quick-settings\nTerminal=false\nStartupNotify=true\n"
    try:
        with open(os.path.join(d, "quick-settings.desktop"), "w") as fh: fh.write(entry)
        for f in os.listdir(d):
            if f.endswith(".desktop") and f != "quick-settings.desktop": os.remove(os.path.join(d, f))
    except OSError as e:
        ctx.log.append("quick settings icon: " + str(e)); return
    def xq(*a):
        return subprocess.run(["xfconf-query", "-c", "xfce4-panel"] + list(a), capture_output=True, text=True, timeout=10)
    try:
        xq("-p", "/plugins/plugin-15/items", "-n", "-a", "-t", "string", "-s", "quick-settings.desktop")
        r = xq("-p", "/panels/panel-1/plugin-ids")
        ids = [int(x) for x in r.stdout.splitlines() if x.strip().isdigit()]
        if 14 in ids:
            ids.remove(14)
            args = ["-p", "/panels/panel-1/plugin-ids", "-n", "-a"]
            for i in ids: args += ["-t", "int", "-s", str(i)]
            xq("-p", "/panels/panel-1/plugin-ids", "-r"); xq(*args)
        subprocess.Popen(["xfce4-panel", "-r"], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception as e:
        ctx.log.append("panel update: " + str(e))
