"""LMG OS 2.1: on some systems upgraded from 2.0 the old keyboard-language plugin (LMG's own plugin-14) stayed on the taskbar, next to the Start button."""
import subprocess

def migrate(ctx):
    def xq(*a): return subprocess.run(["xfconf-query", "-c", "xfce4-panel"] + list(a), capture_output=True, text=True, timeout=10)
    if xq("-p", "/plugins/plugin-14").stdout.strip() != "xkb": return
    ids = [int(x) for x in xq("-p", "/panels/panel-1/plugin-ids").stdout.splitlines() if x.strip().isdigit()]
    if 14 in ids:
        ids.remove(14)
        if not ids: return
        args = ["-p", "/panels/panel-1/plugin-ids", "-n", "-a"]
        for i in ids: args += ["-t", "int", "-s", str(i)]
        xq("-p", "/panels/panel-1/plugin-ids", "-r"); xq(*args)
    xq("-p", "/plugins/plugin-14", "-r", "-R")
    ctx.log.append("old language icon removed from the taskbar")
    subprocess.Popen(["xfce4-panel", "-r"], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
