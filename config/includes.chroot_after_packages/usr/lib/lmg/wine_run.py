#!/usr/bin/python3
"""Open a Windows program (.exe/.msi/.bat/.lnk) like a native one. Log: ~/.cache/lmg/wine.log"""
import os, subprocess, sys, shutil, resource
sys.path.insert(0, "/usr/lib/lmg")
PREFIX = os.path.expanduser("~/.wine")
LOGDIR = os.path.expanduser("~/.cache/lmg"); os.makedirs(LOGDIR, exist_ok=True)
LOG = LOGDIR + "/wine.log"
ENV = dict(os.environ, WINEPREFIX=PREFIX, WINEDEBUG="-all")

def raise_limits():
    """Windows games open thousands of files and map many memory areas: lift the soft open-files limit to the allowed maximum."""
    try:
        soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
        want = hard if hard != resource.RLIM_INFINITY else 1048576
        if soft < want: resource.setrlimit(resource.RLIMIT_NOFILE, (want, hard))
    except Exception: pass

def check_prefix():
    """The usual reasons for "cannot create file / cannot save": a Windows folder owned by root, a full disk, a read-only home."""
    problems = []; free = 0
    try:
        if os.path.isdir(PREFIX) and os.stat(PREFIX).st_uid != os.getuid():
            problems.append("owner")
            subprocess.run(["pkexec", "/usr/lib/lmg/bin/lmg-helper", "fix-home"], timeout=120)
        if os.path.isdir(PREFIX) and not os.access(PREFIX, os.W_OK): problems.append("readonly")
        free = shutil.disk_usage(os.path.expanduser("~")).free
        live = "boot=live" in open("/proc/cmdline").read()
        if free < 300 * 2**20 or (live and free < 4 * 2**30): problems.append("live-space" if live else "space")
    except Exception: pass
    if "live-space" in problems: note("Live session: the free storage here is only %d MB because it lives in RAM, so games report low storage. Install LMG OS to the disk for games." % (free // 2**20))
    if "live-space" in problems: note("Live session: the free storage here is only %d MB because it lives in RAM, so games report low storage. Install LMG OS to the disk for games." % (free // 2**20))
    if "space" in problems: note("Almost no free disk space is left - Windows programs cannot save. Free some space.")
    if "readonly" in problems: note("The Windows folder (~/.wine) is read-only, programs cannot save. See ~/.cache/lmg/wine.log")
    for d in ("Documents", "Downloads"):
        try: os.makedirs(os.path.expanduser("~/" + d), exist_ok=True)
        except Exception: pass
    with open(LOG, "a") as f:
        f.write("prefix check: %s\nmax_map_count=%s\n" % (problems or "ok", open("/proc/sys/vm/max_map_count").read().strip()))
        f.write(subprocess.run(["df", "-h", os.path.expanduser("~"), PREFIX], capture_output=True, text=True).stdout)

def note(txt):
    subprocess.Popen(["notify-send", "-u", "critical", "-t", "10000", "-i", "lmg-windows", "LMG OS", txt], stderr=subprocess.DEVNULL)

def run(cmd, env=None, timeout=None):
    with open(LOG, "a") as f:
        f.write("\n$ " + " ".join(cmd) + "\n"); f.flush()
        try: return subprocess.run(cmd, env=env or ENV, stdout=f, stderr=subprocess.STDOUT, timeout=timeout).returncode
        except Exception as e: f.write(str(e) + "\n"); return 1

def log_has(*words):
    try: t = open(LOG).read()
    except Exception: return False
    return any(w in t for w in words)

def is_pe32(path):
    try:
        d = open(path, "rb").read(4096); off = int.from_bytes(d[0x3c:0x40], "little")
        return d[off:off + 4] == b"PE\0\0" and int.from_bytes(d[off + 4:off + 6], "little") == 0x14c
    except Exception: return False

def have_wine32():
    return subprocess.run(["dpkg", "-s", "wine32:i386"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0

def install_wine32():
    note("Downloading the 32-bit Windows runtime (internet needed, one time)...")
    return subprocess.run(["pkexec", "/usr/lib/lmg/bin/lmg-helper", "wine32"]).returncode == 0

def make_prefix():
    env = dict(ENV, WINEDLLOVERRIDES="mscoree,mshtml=")        # no pop-ups asking for Mono/Gecko
    note("Preparing the Windows environment (first time only)...")
    open(LOG, "w").close()
    run(["wineboot", "-u"], env, timeout=900)
    if log_has("c0000135", "syswow64") and not have_wine32():     # Wine needs its 32-bit half
        if install_wine32():
            shutil.rmtree(PREFIX, ignore_errors=True); open(LOG, "w").close(); run(["wineboot", "-u"], env, timeout=900)
    run(["winecfg", "/v", "win10"], env, timeout=120)

def have_pkg(name):
    return subprocess.run(["dpkg-query", "-W", "-f", "${db:Status-Abbrev}", name], capture_output=True, text=True).stdout.strip().startswith("ii")

def vulkan_gpu():
    try:
        o = subprocess.run(["vulkaninfo", "--summary"], capture_output=True, text=True, timeout=20).stdout
        return any("deviceName" in l and "llvmpipe" not in l for l in o.splitlines())
    except Exception: return False

def ensure_dxvk():
    """Windows Gaming was installed and this computer has Vulkan: games should use DXVK (DirectX over Vulkan), much faster than Wine's own DirectX.
    Done once per Wine folder, at the first launch after Windows Gaming was installed."""
    mark = PREFIX + "/.lmg-dxvk"
    try:
        if os.path.exists(mark) or not have_pkg("libvulkan1:i386") or not vulkan_gpu(): return
        note("Setting up graphics for games (first time, internet may be needed)...")
        for cmd in (["setup_dxvk", "install"], ["winetricks", "-q", "dxvk"]):
            if shutil.which(cmd[0]) and run(cmd, timeout=900) == 0:
                open(mark, "w").write("ok\n"); return
        n = int(open(mark + ".try").read() or 0) + 1 if os.path.exists(mark + ".try") else 1
        open(mark + ".try", "w").write(str(n))
        if n >= 3: open(mark, "w").write("gave up\n")        # do not ask again and again
    except Exception as e:
        open(LOG, "a").write("dxvk setup: %r\n" % (e,))

def ensure_vkd3d():
    """Direct3D 12 games need vkd3d-proton; installed once into the Wine folder."""
    mark = PREFIX + "/.lmg-vkd3d"
    try:
        if os.path.exists(mark) or not vulkan_gpu() or not shutil.which("winetricks"): return
        note("Setting up Direct3D 12 for this game (first time, internet may be needed)...")
        if run(["winetricks", "-q", "vkd3d"], timeout=900) == 0: open(mark, "w").write("ok\n")
        else: open(mark, "w").write("gave up\n")
    except Exception as e: open(LOG, "a").write("vkd3d: %r\n" % (e,))

def restore_compositor():
    subprocess.run(["/usr/local/bin/lmg-session-apply"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)

def game_start(plan):
    """While the game runs: no compositor effects, background programs paused, the machine's performance mode on. Returns the function that undoes it."""
    undone = []
    def sh(*a): return subprocess.run(list(a), capture_output=True, text=True).returncode
    if plan["suspend_compositor"] and sh("pgrep", "-x", "picom") == 0:
        sh("pkill", "-x", "picom")
        # bring the compositor back with the user's own settings (a bare "picom -b" lost the shadows, animations and round menus)
        undone.append(restore_compositor)
        # if this launcher is killed (window closed, logout of the game, crash) the watchdog still brings it back
        try:
            subprocess.Popen(["setsid", "sh", "-c", 'while kill -0 %d 2>/dev/null; do sleep 2; done; sleep 1; pgrep -u $(id -u) -x picom >/dev/null || /usr/local/bin/lmg-session-apply' % os.getpid()],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, start_new_session=True)
        except Exception: pass
    if plan["background"] == "pause":
        stopped = []
        for name in ("tumbler", "tumblerd", "xfce4-notifyd", "evolution-data-server", "trackerd", "tracker-miner-fs-3", "baloo_file"):
            r = subprocess.run(["pgrep", "-u", str(os.getuid()), "-x", name], capture_output=True, text=True)
            for pid in r.stdout.split(): sh("kill", "-STOP", pid); stopped.append(pid)
        if stopped: undone.append(lambda: [sh("kill", "-CONT", p) for p in stopped])
    if plan["cpu_boost"] or plan["gpu_boost"]:
        if sh("pkexec", "/usr/lib/lmg/bin/lmg-helper", "game-boost", "cpu" if plan["cpu_boost"] else "-", "gpu" if plan["gpu_boost"] else "-") == 0:
            undone.append(lambda: sh("pkexec", "/usr/lib/lmg/bin/lmg-helper", "game-unboost"))
    def undo():
        for f in reversed(undone):
            try: f()
            except Exception: pass
    return undo

def main():
    if len(sys.argv) < 2: return 1
    path = os.path.abspath(sys.argv[1]); low = path.lower()
    if low.endswith(".exe") and is_pe32(path) and not have_wine32():
        if not install_wine32(): note("Could not install the 32-bit runtime. See ~/.cache/lmg/wine.log"); return 1
    raise_limits(); check_prefix()
    if not os.path.isfile(PREFIX + "/system.reg"): make_prefix()
    try:
        import wine_drives; wine_drives.sync(PREFIX)           # the computer's disks as drive letters (the installers can browse them)
    except Exception as e: open(LOG, "a").write("drive sync: %r\n" % (e,))
    ensure_dxvk()
    os.chdir(os.path.dirname(path))
    cmd = ["wine", "msiexec", "/i", path] if low.endswith(".msi") else ["wine", "start", "/unix", path]
    env = ENV
    cap = "/usr/lib/lmg/native/lmg-statfs-cap.so"
    if low.endswith(".exe") and is_pe32(path) and os.path.exists(cap) and not os.environ.get("LMG_NO_STATFS_CAP"):
        # old 32-bit games overflow when they read a big free disk space ("less than 5 MB of storage"): report at most ~1.9 GB
        env = dict(ENV, LD_PRELOAD=cap + (":" + ENV["LD_PRELOAD"] if ENV.get("LD_PRELOAD") else ""))
    env = dict(env, mesa_glthread="true")                      # helps Wine's OpenGL path (games on graphics cards without Vulkan)
    try:
        import lmg_hud                                            # the "show FPS and temperatures" switches of the Gaming page apply to every Windows program
        force = {"1": True, "0": False}.get(os.environ.get("LMG_FPS"))
        env = dict(env, **lmg_hud.env(force))
    except Exception as e: open(LOG, "a").write("hud: %r\n" % (e,))
    plan = None
    try:
        import game_hw, game_profiles
        hw = game_hw.detect()
        plan = game_profiles.plan(path, hw, game_profiles.head_bytes(path) if low.endswith(".exe") else b"", screen=game_hw.screen_size(),
                                  have_gamescope=bool(shutil.which("gamescope")))
        if low.endswith(".exe"):
            env = dict(env, **{k: v for k, v in plan["env"].items() if k not in env or k in ("DXVK_CONFIG",)})
            if plan["api"] == "d3d12": ensure_vkd3d()
            if plan["gamescope"]: cmd = plan["gamescope"] + ["wine", "start", "/wait", "/unix", path]
            elif plan["suspend_compositor"] or plan["background"] != "none": cmd = ["wine", "start", "/wait", "/unix", path]
            open(LOG, "a").write("game plan: %s tier=%s api=%s scale=%s\n" % (plan["name"], plan["tier"], plan["api"], plan["scale"]))
    except Exception as e: open(LOG, "a").write("game plan: %r\n" % (e,)); plan = None
    undo = game_start(plan) if plan and low.endswith(".exe") else None
    import signal
    def _bye(*a): raise SystemExit(1)                              # closing the launcher must still undo everything below
    for sg in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
        try: signal.signal(sg, _bye)
        except Exception: pass
    try: rc = run(cmd, env)
    finally:
        if undo: undo()
    if rc != 0: note("The Windows program reported an error. Details: ~/.cache/lmg/wine.log")
    return rc
if __name__ == "__main__":
    sys.exit(main())
