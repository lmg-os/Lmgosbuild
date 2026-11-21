"""Numbers for the LMG Task Manager (no GTK, testable): processes grouped by program, totals, rates, disks, autostart entries."""
import glob, os, time
import psutil

HIST = 60                                  # seconds of history kept for the graphs

def group_name(name, cmdline):
    """Browsers, Wine, etc. run many processes: the user sees one line per program."""
    n = (name or "").strip()
    low = n.lower()
    if low in ("wine", "wine64", "wine-preloader", "wineserver") or low.endswith(".exe"):
        return "Windows programs (Wine)" if low in ("wine", "wine64", "wine-preloader", "wineserver") else n
    if low.startswith(("firefox", "web content", "isolated web", "rdd process", "socket process", "gpu process", "utility process")): return "Firefox"
    return n or "?"

class Sampler:
    """Call sample() every second or two; read .procs, .cpu, .mem, .disk, .net, .history."""
    def __init__(self, all_users=False):
        self.all_users = all_users
        self.cores = psutil.cpu_count() or 1
        self.p = {}                        # pid -> (Process, last_io_total, last_time)
        self.procs = []
        self.history = {"cpu": [0.0] * HIST, "mem": [0.0] * HIST, "disk_r": [0.0] * HIST, "disk_w": [0.0] * HIST, "net_s": [0.0] * HIST, "net_r": [0.0] * HIST}
        self._disk = psutil.disk_io_counters(); self._net = psutil.net_io_counters(); self._t = time.time()
        self.cpu = 0.0; self.mem = 0.0; self.disk_r = 0.0; self.disk_w = 0.0; self.net_s = 0.0; self.net_r = 0.0
        psutil.cpu_percent(None)

    def _push(self, key, v):
        h = self.history[key]; h.append(v); del h[:-HIST]

    def sample(self, procs=True):
        now = time.time(); dt = max(0.2, now - self._t); self._t = now
        self.cpu = psutil.cpu_percent(None); self.mem = psutil.virtual_memory().percent
        d = psutil.disk_io_counters(); n = psutil.net_io_counters()
        if d and self._disk: self.disk_r = (d.read_bytes - self._disk.read_bytes) / dt; self.disk_w = (d.write_bytes - self._disk.write_bytes) / dt
        if n and self._net: self.net_s = (n.bytes_sent - self._net.bytes_sent) / dt; self.net_r = (n.bytes_recv - self._net.bytes_recv) / dt
        self._disk, self._net = d, n
        for k, v in (("cpu", self.cpu), ("mem", self.mem), ("disk_r", self.disk_r), ("disk_w", self.disk_w), ("net_s", self.net_s), ("net_r", self.net_r)): self._push(k, v)
        if not procs: return self.procs
        uid = os.getuid(); seen = set(); groups = {}
        for pr in psutil.process_iter(["pid", "name", "memory_info", "username"]):
            try:
                pid = pr.info["pid"]
                if not self.all_users and pr.uids().real != uid: continue
                seen.add(pid)
                if pid not in self.p: self.p[pid] = [pr, None, now]; pr.cpu_percent(None)
                ent = self.p[pid]; cpu = ent[0].cpu_percent(None) / self.cores
                rate = 0.0
                try:
                    io = ent[0].io_counters(); tot = io.read_bytes + io.write_bytes
                    if ent[1] is not None: rate = max(0, (tot - ent[1]) / max(0.2, now - ent[2]))
                    ent[1] = tot; ent[2] = now
                except (psutil.AccessDenied, AttributeError, OSError): pass
                rss = pr.info["memory_info"].rss if pr.info["memory_info"] else 0
                try: cmd = " ".join(pr.cmdline())
                except Exception: cmd = ""
                g = groups.setdefault(group_name(pr.info["name"], cmd), {"pids": [], "cpu": 0.0, "mem": 0, "disk": 0.0, "cmd": cmd, "user": pr.info["username"] or ""})
                g["pids"].append(pid); g["cpu"] += cpu; g["mem"] += rss; g["disk"] += rate
            except (psutil.NoSuchProcess, psutil.ZombieProcess, psutil.AccessDenied): pass
        for pid in list(self.p):
            if pid not in seen: del self.p[pid]
        self.procs = [dict(name=k, **v) for k, v in groups.items()]
        return self.procs

def cpu_info():
    model = ""
    try:
        for l in open("/proc/cpuinfo"):
            if l.startswith("model name"): model = l.split(":", 1)[1].strip(); break
    except OSError: pass
    f = psutil.cpu_freq()
    return {"model": model or "CPU", "cores": psutil.cpu_count(logical=False) or 0, "threads": psutil.cpu_count() or 1,
            "mhz": int(f.current) if f else 0, "procs": len(psutil.pids()), "uptime": int(time.time() - psutil.boot_time())}

def mem_info():
    v = psutil.virtual_memory(); s = psutil.swap_memory()
    return {"total": v.total, "used": v.total - v.available, "available": v.available, "cached": getattr(v, "cached", 0), "swap_total": s.total, "swap_used": s.used}

def disks():
    out = []
    for p in psutil.disk_partitions(all=False):
        if p.fstype in ("squashfs", "iso9660", "overlay", "tmpfs", "devtmpfs") or p.mountpoint.startswith(("/snap", "/boot/efi")): continue
        try: u = psutil.disk_usage(p.mountpoint)
        except OSError: continue
        out.append({"dev": p.device, "mount": p.mountpoint, "fs": p.fstype, "total": u.total, "used": u.used, "percent": u.percent})
    return out

def uptime_text(sec):
    d, r = divmod(int(sec), 86400); h, r = divmod(r, 3600); m = r // 60
    return "%d:%02d:%02d" % (d, h, m)

def rate_text(bps):
    for u in ("B/s", "KB/s", "MB/s", "GB/s"):
        if bps < 1024 or u == "GB/s": return ("%.0f %s" if u == "B/s" else "%.1f %s") % (bps, u)
        bps /= 1024

# ---- programs that start with the user's session ----
AUTOSTART_DIRS = (os.path.expanduser("~/.config/autostart"), "/etc/xdg/autostart")

def _kv(path):
    d = {}
    try:
        for l in open(path, encoding="utf-8", errors="replace"):
            if l.startswith("[") and d: break
            if "=" in l and not l.startswith("#"): k, v = l.split("=", 1); d.setdefault(k.strip(), v.strip())
    except OSError: pass
    return d

def autostart_entries(lang="en"):
    """[{file, name, exec, enabled, user, locked}]: the user's own entry beats the system one with the same name."""
    from_user = {}; res = {}
    for dpath in AUTOSTART_DIRS:
        for f in sorted(glob.glob(os.path.join(dpath, "*.desktop"))):
            fn = os.path.basename(f)
            if fn in res: continue
            d = _kv(f)
            if d.get("NoDisplay", "").lower() == "true" and d.get("Hidden", "").lower() != "true": continue
            name = d.get("Name[%s]" % lang) or d.get("Name") or fn[:-8]
            hidden = d.get("Hidden", "").lower() == "true" or d.get("X-GNOME-Autostart-enabled", "true").lower() == "false"
            res[fn] = {"file": fn, "name": name, "exec": d.get("Exec", ""), "enabled": not hidden, "user": dpath == AUTOSTART_DIRS[0]}
    return sorted(res.values(), key=lambda e: e["name"].lower())

def set_autostart(fn, enabled):
    """Disable/enable by writing a user copy with Hidden=true/false (never touches /etc)."""
    udir = AUTOSTART_DIRS[0]; os.makedirs(udir, exist_ok=True); dst = os.path.join(udir, fn)
    src = dst if os.path.exists(dst) else os.path.join(AUTOSTART_DIRS[1], fn)
    lines = []
    try: lines = open(src, encoding="utf-8", errors="replace").read().split("\n")
    except OSError: lines = ["[Desktop Entry]", "Type=Application", "Name=" + fn[:-8], "Exec=" + fn[:-8]]
    val = "false" if enabled else "true"; done = False
    for i, l in enumerate(lines):
        if l.startswith("Hidden="): lines[i] = "Hidden=" + val; done = True
    if not done:
        idx = next((i for i, l in enumerate(lines) if l.strip() == "[Desktop Entry]"), -1)
        lines.insert(idx + 1, "Hidden=" + val)
    tmp = dst + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f: f.write("\n".join(lines).rstrip("\n") + "\n")
    os.replace(tmp, dst)
