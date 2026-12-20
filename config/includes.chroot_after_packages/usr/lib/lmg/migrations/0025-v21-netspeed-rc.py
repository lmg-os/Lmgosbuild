"""LMG OS 2.1: the taskbar speed meter showed "(genmon)XXX" because genmon's own settings file was missing."""
import os, subprocess, importlib.util

def migrate(ctx):
    p = os.path.expanduser("~/.config/xfce4/panel/genmon-16.rc")
    try:
        if os.path.exists(p) and "lmg-netspeed" in open(p).read(): return
    except OSError: pass
    spec = importlib.util.spec_from_file_location("m21", os.path.join(os.path.dirname(os.path.abspath(__file__)), "0021-v21-netspeed.py"))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); m.write_rc()
    subprocess.Popen(["xfce4-panel", "-r"], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
