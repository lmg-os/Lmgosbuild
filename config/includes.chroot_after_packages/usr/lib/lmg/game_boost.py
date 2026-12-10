"""LMG Game Boost: what the "turbo" animation says is really done here, and only what really succeeded is shown.
apply(opts) -> (undo, results). results = [{"key","ok","word","line"}] with the real numbers (threads set to performance, MB of memory freed, ...)."""
import json, os, subprocess, signal, time

HELPER = "/usr/lib/lmg/bin/lmg-helper"
BG = ("tumbler", "tumblerd", "evolution-data-server", "trackerd", "tracker-miner-fs-3", "baloo_file")

def _sh(*a, timeout=60):
    try: return subprocess.run(list(a), capture_output=True, text=True, timeout=timeout)
    except Exception: return None

def mem_available_mb():
    try:
        for ln in open("/proc/meminfo"):
            if ln.startswith("MemAvailable:"): return int(ln.split()[1]) // 1024
    except Exception: pass
    return 0

def parse_boost_output(text):
    """'game boost on cpu=8 gpu=1 ram=1' -> {'cpu': 8, 'gpu': 1, 'ram': 1}"""
    out = {}
    for k, v in (p.split("=") for p in (text or "").split() if "=" in p):
        try: out[k] = int(v)
        except ValueError: pass
    return out

def result(key, ok, word, line): return {"key": key, "ok": bool(ok), "word": word, "line": line}

def apply(opts=None):
    """opts: cpu, gpu, ram, background, compositor (all default True)."""
    o = dict(cpu=True, gpu=True, ram=True, background=True, compositor=True); o.update(opts or {})
    undone, res = [], []
    before = mem_available_mb()
    if o["cpu"] or o["gpu"] or o["ram"]:
        r = _sh("pkexec", HELPER, "game-boost", "cpu" if o["cpu"] else "-", "gpu" if o["gpu"] else "-", "ram" if o["ram"] else "-", timeout=40)
        n = parse_boost_output(r.stdout) if r is not None and r.returncode == 0 else {}
        if r is not None and r.returncode == 0: undone.append(lambda: _sh("pkexec", HELPER, "game-unboost"))
        if o["cpu"]:
            c = n.get("cpu", 0); res.append(result("cpu", c > 0, "CPU UNLOCKED", "> CPU PERFORMANCE MODE %d CORES" % c))
        if o["gpu"] and n.get("gpu", 0) > 0: res.append(result("gpu", True, "GPU BOOST", "> GPU CLOCK RAISED"))
        if o["ram"] and n.get("ram"):
            time.sleep(0.3); freed = max(0, mem_available_mb() - before)
            res.append(result("ram", True, "RAM CLEANED", "> RAM CLEANED %d MB FREE" % mem_available_mb() if freed < 20 else "> RAM CLEANED +%d MB" % freed))
    if o["compositor"]:
        r = _sh("pgrep", "-u", str(os.getuid()), "-x", "picom")
        if r is not None and r.returncode == 0:
            _sh("pkill", "-u", str(os.getuid()), "-x", "picom"); undone.append(restore_compositor)
            res.append(result("fx", True, "EFFECTS OFF", "> DESKTOP EFFECTS OFF"))
    if o["background"]:
        stopped = []
        for name in BG:
            r = _sh("pgrep", "-u", str(os.getuid()), "-x", name)
            for pid in (r.stdout.split() if r is not None else []):
                if _sh("kill", "-STOP", pid) is not None: stopped.append(pid)
        if stopped:
            undone.append(lambda: [_sh("kill", "-CONT", p) for p in stopped])
            res.append(result("bg", True, "BACKGROUND PAUSED", "> BACKGROUND TASKS PAUSED %d" % len(stopped)))
    def undo():
        for f in reversed(undone):
            try: f()
            except Exception: pass
    return undo, res

def restore_compositor():
    subprocess.run(["/usr/local/bin/lmg-session-apply"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
    _sh("xfdesktop", "--reload", timeout=15)      # the wallpaper and icons are painted again at once (otherwise the desktop can stay black for a moment)

def compositor_running():
    r = _sh("pgrep", "-u", str(os.getuid()), "-x", "picom"); return r is not None and r.returncode == 0

def compositor_off():
    """Stops picom. Returns True if it was running (the caller then must call restore_compositor() at the end)."""
    if not compositor_running(): return False
    _sh("pkill", "-u", str(os.getuid()), "-x", "picom"); return True

def words_for(results, title_extra=()):
    """The animation's words: TURBO BOOST + one per thing that really happened + a closing word."""
    w = ["TURBO", "BOOST"] + [r["word"] for r in results if r["ok"]]
    if any(r["ok"] for r in results): w.append("READY")
    return w + list(title_extra)

def lines_for(results): return [r["line"] for r in results if r["ok"]]

def save_last(results, path=None):
    path = path or os.path.expanduser("~/.cache/lmg/last-boost.json")
    try: os.makedirs(os.path.dirname(path), exist_ok=True); json.dump(results, open(path, "w"))
    except Exception: pass
