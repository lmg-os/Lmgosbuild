#!/usr/bin/python3
"""LMG live wallpaper: plays a video you choose behind the icons. Nothing is bundled; nothing runs unless you turn it on.
  lmg-livewall start|stop|restart|status        (settings: live_on, live_video in ~/.config/lmg/settings.json)
A small GTK window of the DESKTOP type (below everything, below the icon layer) hosts mpv (--wid). The video pauses while a window is maximized
or full screen, so it costs nothing when you work, and no sound is played."""
import json, os, re, signal, socket, subprocess, sys, time

CONF = os.path.expanduser("~/.config/lmg/settings.json")
RUN = os.environ.get("XDG_RUNTIME_DIR", "/tmp")
PIDF = os.path.join(RUN, "lmg-livewall.pid"); SOCK = os.path.join(RUN, "lmg-livewall.sock")

def settings():
    try:
        with open(CONF) as f: d = json.load(f)
    except Exception: d = {}
    return bool(d.get("live_on")), d.get("live_video") or ""

def running():
    try:
        pid = int(open(PIDF).read()); os.kill(pid, 0)
        if b"lmg_livewall" not in open("/proc/%d/cmdline" % pid, "rb").read(): return 0
        return pid
    except Exception: return 0

def mpv_cmd(video, wid):
    return ["mpv", "--wid=%d" % wid, "--vo=gpu,x11", "--no-audio", "--loop-file=inf", "--no-osc", "--no-input-default-bindings", "--input-cursor=no", "--cursor-autohide=no",
            "--hwdec=auto-safe", "--cache=no", "--demuxer-max-bytes=8MiB", "--demuxer-max-back-bytes=1MiB", "--vd-lavc-threads=2", "--keepaspect=yes", "--panscan=1.0",
            "--really-quiet", "--no-terminal", "--input-ipc-server=" + SOCK, "--idle=no", "--", video]

def mpv_send(cmd):
    try:
        s = socket.socket(socket.AF_UNIX); s.settimeout(1); s.connect(SOCK); s.sendall((json.dumps({"command": cmd}) + "\n").encode()); s.close()
    except Exception: pass

def covered():
    """True when the active window is maximized or full screen (the wallpaper cannot be seen then)."""
    try:
        w = re.search(r"0x[0-9a-fA-F]+", subprocess.run(["xprop", "-root", "_NET_ACTIVE_WINDOW"], capture_output=True, text=True, timeout=2).stdout)
        if not w or int(w.group(0), 16) == 0: return False
        st = subprocess.run(["xprop", "-id", w.group(0), "_NET_WM_STATE"], capture_output=True, text=True, timeout=2).stdout
        return "FULLSCREEN" in st or "MAXIMIZED_HORZ" in st and "MAXIMIZED_VERT" in st
    except Exception: return False

def serve(video):
    import gi
    gi.require_version("Gtk", "3.0"); gi.require_version("Gdk", "3.0"); gi.require_version("GdkX11", "3.0")
    from gi.repository import Gtk, Gdk, GLib, GdkX11
    w = Gtk.Window(); w.set_type_hint(Gdk.WindowTypeHint.DESKTOP); w.set_decorated(False); w.set_skip_taskbar_hint(True); w.set_skip_pager_hint(True); w.stick()
    scr = Gdk.Screen.get_default(); w.set_default_size(scr.get_width(), scr.get_height()); w.move(0, 0)
    w.set_app_paintable(False); w.show_all(); w.get_window().move_resize(0, 0, scr.get_width(), scr.get_height())
    proc = subprocess.Popen(mpv_cmd(video, w.get_window().get_xid()), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    state = {"paused": False}
    def tick():
        if proc.poll() is not None: Gtk.main_quit(); return False
        c = covered()
        if c != state["paused"]: state["paused"] = c; mpv_send(["set_property", "pause", c])
        return True
    GLib.timeout_add(3000, tick)
    def bye(*_):
        try: proc.terminate()
        except Exception: pass
        Gtk.main_quit()
    signal.signal(signal.SIGTERM, bye); signal.signal(signal.SIGINT, bye)
    Gtk.main()
    try: proc.terminate()
    except Exception: pass

def start():
    on, video = settings()
    if not on or not video or not os.path.isfile(video) or running(): return 0
    if subprocess.run(["which", "mpv"], capture_output=True).returncode != 0: return 1
    p = subprocess.Popen([sys.executable, os.path.abspath(__file__), "serve", video], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    open(PIDF, "w").write(str(p.pid)); return 0

def stop():
    pid = running()
    if pid:
        try: os.kill(pid, signal.SIGTERM)
        except Exception: pass
        for _ in range(30):
            try: os.kill(pid, 0); time.sleep(0.1)
            except Exception: break
    for f in (PIDF, SOCK):
        try: os.remove(f)
        except Exception: pass
    return 0

def main(a):
    c = a[1] if len(a) > 1 else "start"
    if c == "serve": serve(a[2]); return 0
    if c == "stop": return stop()
    if c == "restart": stop(); return start()
    if c == "status": print("playing" if running() else "off"); return 0
    return start()

if __name__ == "__main__": sys.exit(main(sys.argv))
