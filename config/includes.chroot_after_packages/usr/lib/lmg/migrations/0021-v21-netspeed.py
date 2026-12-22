"""LMG OS 2.1: download/upload speed on the taskbar (xfce4-genmon). Added for upgraded users only when the plugin is installed on this system."""
import glob, os, subprocess

RC = """Command=/usr/lib/lmg/bin/lmg-netspeed
UseLabel=0
Text=
UpdatePeriod=1000
Font=Sans 7
"""

def write_rc():
    """xfce4-genmon keeps its settings in genmon-16.rc, not in xfconf: without this file the taskbar shows "(genmon)XXX"."""
    p = os.path.expanduser("~/.config/xfce4/panel/genmon-16.rc")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w").write(RC)

def migrate(ctx):
    if not glob.glob("/usr/lib/*/xfce4/panel/plugins/libgenmon.so"): return
    def xq(*a): return subprocess.run(["xfconf-query", "-c", "xfce4-panel"] + list(a), capture_output=True, text=True, timeout=10)
    try:
        r = xq("-p", "/panels/panel-1/plugin-ids")
        ids = [int(x) for x in r.stdout.splitlines() if x.strip().isdigit()]
        if not ids or 16 in ids: return
        for prop, typ, val in (("", "string", "genmon"), ("/command", "string", "/usr/lib/lmg/bin/lmg-netspeed"), ("/update-period", "uint", "1000"),
                               ("/use-label", "bool", "false"), ("/font", "string", "Sans 7")):
            xq("-p", "/plugins/plugin-16" + prop, "-n", "-t", typ, "-s", val)
        write_rc()
        ids.insert(ids.index(9) + 1 if 9 in ids else len(ids), 16)
        args = ["-p", "/panels/panel-1/plugin-ids", "-n", "-a"]
        for i in ids: args += ["-t", "int", "-s", str(i)]
        xq("-p", "/panels/panel-1/plugin-ids", "-r"); xq(*args)
        subprocess.Popen(["xfce4-panel", "-r"], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception as e:
        ctx.log.append("netspeed: " + str(e))
