"""Extra Minesword Services pages: system health, startup programs, logs, network, big files. Everything here runs as the user (read-only or the user's own files)."""
import os, re, shutil, subprocess, threading
from lmgcommon import *
from modules.settings_more import L

def _sh(cmd, timeout=20):
    try: return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stdout.strip()
    except Exception: return ""

def human(n):
    for u in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or u == "TB": return "%.0f %s" % (n, u) if u == "B" else "%.1f %s" % (n, u)
        n /= 1024.0

def health_facts():
    """[(label, value, level)] level: ok / warn / bad. Pure reads of /proc and /sys, so it works without root."""
    out = []
    try:
        up = float(open("/proc/uptime").read().split()[0]); d, r = divmod(int(up), 86400)
        out.append((L("Uptime", "مدت روشن بودن"), "%dd %02d:%02d" % (d, r // 3600, r % 3600 // 60), "ok"))
    except Exception: pass
    try:
        mi = {l.split(":")[0]: int(l.split()[1]) * 1024 for l in open("/proc/meminfo")}
        used = mi["MemTotal"] - mi.get("MemAvailable", 0); pct = used * 100 // mi["MemTotal"]
        out.append((L("Memory", "حافظهٔ رم"), "%s / %s (%d%%)" % (human(used), human(mi["MemTotal"]), pct), "bad" if pct > 90 else "warn" if pct > 75 else "ok"))
        if mi.get("SwapTotal"): out.append((L("Swap used", "سواپ مصرف‌شده"), human(mi["SwapTotal"] - mi.get("SwapFree", 0)), "ok"))
    except Exception: pass
    try:
        l1 = float(open("/proc/loadavg").read().split()[0]); n = os.cpu_count() or 1
        out.append((L("CPU load", "بار پردازنده"), "%.2f (%d cores)" % (l1, n), "bad" if l1 > n * 1.5 else "warn" if l1 > n else "ok"))
    except Exception: pass
    for mp in ("/", "/home"):
        try:
            if mp == "/home" and os.stat("/home").st_dev == os.stat("/").st_dev: continue
            u = shutil.disk_usage(mp); pct = u.used * 100 // u.total
            out.append((L("Disk ", "دیسک ") + mp, "%s free of %s (%d%% used)" % (human(u.free), human(u.total), pct), "bad" if pct > 95 else "warn" if pct > 85 else "ok"))
        except Exception: pass
    try:
        temps = []
        for z in os.listdir("/sys/class/thermal"):
            if z.startswith("thermal_zone"): temps.append(int(open("/sys/class/thermal/%s/temp" % z).read()) / 1000.0)
        if temps: m = max(temps); out.append((L("Hottest sensor", "داغ‌ترین سنسور"), "%.0f °C" % m, "bad" if m > 90 else "warn" if m > 78 else "ok"))
    except Exception: pass
    try:
        bat = [d for d in os.listdir("/sys/class/power_supply") if d.startswith("BAT")]
        if bat:
            c = int(open("/sys/class/power_supply/%s/capacity" % bat[0]).read()); out.append((L("Battery", "باتری"), "%d%%" % c, "bad" if c < 10 else "warn" if c < 25 else "ok"))
    except Exception: pass
    f = _sh(["systemctl", "--failed", "--no-legend", "--plain"])
    n = len([x for x in f.splitlines() if x.strip()])
    out.append((L("Failed services", "سرویس‌های خراب"), str(n), "warn" if n else "ok"))
    return out

def startup_entries(user_dir=None, system_dir="/etc/xdg/autostart"):
    """Programs that start at login: [(file, name, enabled, system?)]. A user copy with Hidden=true overrides a system entry."""
    user_dir = user_dir or os.path.expanduser("~/.config/autostart"); seen = {}
    def parse(p):
        d = {}
        try:
            for l in open(p, errors="ignore"):
                if "=" in l and not l.startswith("#") and l.split("=", 1)[0] in ("Name", "Hidden", "OnlyShowIn", "NotShowIn", "X-GNOME-Autostart-enabled"): d.setdefault(l.split("=", 1)[0], l.split("=", 1)[1].strip())
        except OSError: pass
        return d
    for base, system in ((system_dir, True), (user_dir, False)):
        try: names = sorted(os.listdir(base))
        except OSError: continue
        for f in names:
            if not f.endswith(".desktop"): continue
            d = parse(os.path.join(base, f)); en = d.get("Hidden", "false").lower() != "true" and d.get("X-GNOME-Autostart-enabled", "true").lower() != "false"
            if system and d.get("OnlyShowIn") and "XFCE" not in d["OnlyShowIn"]: continue
            seen[f] = (f, d.get("Name", f[:-8]), en, system and f not in seen or seen.get(f, (0, 0, 0, False))[3])
    return sorted(seen.values(), key=lambda e: e[1].lower())

def set_startup(fname, enabled, user_dir=None, system_dir="/etc/xdg/autostart"):
    """Switch one startup program on/off by writing the user's own copy (never touches /etc)."""
    if not re.fullmatch(r"[A-Za-z0-9_.+-]+\.desktop", fname): return False
    user_dir = user_dir or os.path.expanduser("~/.config/autostart"); os.makedirs(user_dir, exist_ok=True)
    dst = os.path.join(user_dir, fname); src = dst if os.path.exists(dst) else os.path.join(system_dir, fname)
    try: lines = open(src, errors="ignore").read().splitlines()
    except OSError: lines = ["[Desktop Entry]", "Type=Application", "Name=" + fname[:-8], "Exec=" + fname[:-8]]
    lines = [l for l in lines if not l.startswith("Hidden=")]
    if not enabled:
        i = next((k for k, l in enumerate(lines) if l.strip() == "[Desktop Entry]"), -1); lines.insert(i + 1, "Hidden=true")
    open(dst, "w").write("\n".join(lines) + "\n"); return True

def big_items(root, limit=15):
    """The largest top-level items under root: [(bytes, path)] (one level, du-style, errors ignored)."""
    out = []
    try: names = os.listdir(root)
    except OSError: return out
    for n in names:
        p = os.path.join(root, n); tot = 0
        try:
            if os.path.islink(p): continue
            if os.path.isfile(p): tot = os.path.getsize(p)
            else:
                for dp, dn, fn in os.walk(p, onerror=lambda e: None):
                    for f in fn:
                        try: tot += os.lstat(os.path.join(dp, f)).st_size
                        except OSError: pass
        except OSError: continue
        out.append((tot, p))
    return sorted(out, reverse=True)[:limit]


class _Base(PageBase):
    def __init__(self, win, title, sub):
        super().__init__(win); self.box.pack_start(heading(title, sub), False, False, 0)
        self.body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8); self.box.pack_start(card(self.body), False, False, 0)
    def clear(self):
        for c in self.body.get_children(): self.body.remove(c)
    def bg(self, work, done):
        def go():
            try: r = work()
            except Exception as e: r = e
            GLib.idle_add(lambda: (done(r), False)[1])
        threading.Thread(target=go, daemon=True).start()
    def log_view(self, text):
        tv = Gtk.TextView(editable=False, monospace=True, wrap_mode=Gtk.WrapMode.WORD_CHAR); tv.get_buffer().set_text(text)
        sw = Gtk.ScrolledWindow(); sw.set_size_request(-1, 320); sw.add(tv); return sw


class HealthPage(_Base):
    def __init__(self, win):
        super().__init__(win, L("System health", "سلامت سیستم"), L("A quick look at memory, disk, heat, battery and broken services.", "نگاه سریع به رم، دیسک، دما، باتری و سرویس‌های خراب."))
        b = Gtk.Button(label=L("Refresh", "تازه‌سازی")); b.connect("clicked", lambda *_: self.on_show()); self.box.pack_start(b, False, False, 0)
    def on_show(self):
        self.bg(health_facts, self.fill)
    def fill(self, facts):
        self.clear()
        if isinstance(facts, Exception): facts = []
        icon = {"ok": "✔", "warn": "⚠", "bad": "✖"}
        for lab, val, lvl in facts:
            h = Gtk.Box(spacing=10); h.pack_start(Gtk.Label(label=lab, xalign=0), True, True, 0)
            v = Gtk.Label(label="%s  %s" % (icon[lvl], val), xalign=1); h.pack_end(v, False, False, 0)
            if lvl != "ok": v.get_style_context().add_class("lmg-sub")
            self.body.pack_start(h, False, False, 0)
        self.body.show_all()


class StartupPage(_Base):
    def __init__(self, win):
        super().__init__(win, L("Startup programs", "برنامه‌های شروع"), L("Choose what starts when you sign in. Fewer programs means a faster desktop.", "انتخاب کنید چه چیزی بعد از ورود اجرا شود. برنامهٔ کمتر یعنی دسکتاپ سریع‌تر."))
    def on_show(self):
        self.clear()
        for f, name, en, system in startup_entries():
            h = Gtk.Box(spacing=10); h.pack_start(Gtk.Label(label=name, xalign=0), True, True, 0)
            sw = Gtk.Switch(active=en, valign=Gtk.Align.CENTER); sw.connect("notify::active", lambda w, _p, f=f: set_startup(f, w.get_active())); h.pack_end(sw, False, False, 0)
            self.body.pack_start(h, False, False, 0)
        self.body.show_all()


class LogsPage(_Base):
    def __init__(self, win):
        super().__init__(win, L("Logs", "گزارش‌های سیستم"), L("Errors since this boot, to find out why something went wrong.", "خطاهای این بار روشن شدن؛ برای پیدا کردن دلیل مشکل."))
        self.mode = Gtk.ComboBoxText()
        for k, v in (("err", L("Errors (this boot)", "خطاها (این بار)")), ("warning", L("Warnings and errors", "هشدارها و خطاها")), ("prev", L("Errors (previous boot)", "خطاها (بار قبل)")), ("dmesg", L("Kernel messages", "پیام‌های هسته"))): self.mode.append(k, v)
        self.mode.set_active(0); self.mode.connect("changed", lambda *_: self.on_show()); self.box.pack_start(self.mode, False, False, 0)
    def on_show(self):
        m = self.mode.get_active_id() or "err"
        cmd = {"err": ["journalctl", "-b", "-p", "err", "--no-pager", "-n", "300"], "warning": ["journalctl", "-b", "-p", "warning", "--no-pager", "-n", "300"],
               "prev": ["journalctl", "-b", "-1", "-p", "err", "--no-pager", "-n", "300"], "dmesg": ["journalctl", "-k", "-b", "--no-pager", "-n", "300"]}[m]
        self.bg(lambda: _sh(cmd, 25) or L("(nothing here — or you may need to be in the 'systemd-journal' group)", "(چیزی نیست — یا باید عضو گروه systemd-journal باشید)"), self.fill)
    def fill(self, text):
        self.clear(); self.body.pack_start(self.log_view(str(text)), True, True, 0); self.body.show_all()


class NetPage(_Base):
    def __init__(self, win):
        super().__init__(win, L("Network check", "بررسی شبکه"), L("Find out where the internet connection breaks: cable/Wi-Fi, router, internet, or DNS.", "پیدا کنید اتصال اینترنت کجا قطع است: کابل/وای‌فای، مودم، اینترنت یا DNS."))
        b = Gtk.Button(label=L("Run the check", "اجرای بررسی")); b.connect("clicked", lambda *_: self.on_show()); self.box.pack_start(b, False, False, 0)
    @staticmethod
    def check():
        res = []; gw = _sh(["sh", "-c", "ip route | awk '/default/ {print $3; exit}'"])
        res.append((L("Connected to a network", "وصل به شبکه"), bool(gw), gw or L("no default route", "مسیر پیش‌فرض ندارد")))
        if gw: res.append((L("Router answers", "مودم پاسخ می‌دهد"), subprocess.run(["ping", "-c", "1", "-W", "2", gw], capture_output=True).returncode == 0, gw))
        res.append((L("Internet reachable (1.1.1.1)", "دسترسی به اینترنت (1.1.1.1)"), subprocess.run(["ping", "-c", "1", "-W", "3", "1.1.1.1"], capture_output=True).returncode == 0, ""))
        import socket
        try: socket.setdefaulttimeout(4); ip = socket.gethostbyname("debian.org"); ok = True
        except Exception: ip = ""; ok = False
        res.append((L("DNS works (debian.org)", "DNS کار می‌کند (debian.org)"), ok, ip))
        return res, _sh(["sh", "-c", "ip -brief addr; echo; nmcli -t -f ACTIVE,SSID,SIGNAL dev wifi 2>/dev/null | grep '^yes' || true"])
    def on_show(self): self.bg(self.check, self.fill)
    def fill(self, r):
        self.clear()
        if isinstance(r, Exception): return
        res, info = r
        for lab, ok, extra in res:
            h = Gtk.Box(spacing=10); h.pack_start(Gtk.Label(label=lab, xalign=0), True, True, 0); h.pack_end(Gtk.Label(label=("✔ " if ok else "✖ ") + extra, xalign=1), False, False, 0); self.body.pack_start(h, False, False, 0)
        self.body.pack_start(self.log_view(info), False, False, 0); self.body.show_all()


class BigFilesPage(_Base):
    def __init__(self, win):
        super().__init__(win, L("What takes the space", "چه چیزی جا می‌گیرد"), L("The biggest folders and files in your home folder.", "بزرگ‌ترین پوشه‌ها و فایل‌های پوشهٔ خانه."))
    def on_show(self):
        self.clear(); self.body.pack_start(Gtk.Label(label=L("Scanning…", "در حال بررسی…"), xalign=0), False, False, 0); self.body.show_all()
        self.bg(lambda: big_items(os.path.expanduser("~")), self.fill)
    def fill(self, items):
        self.clear()
        if isinstance(items, Exception): items = []
        for size, p in items:
            h = Gtk.Box(spacing=10); l = Gtk.Label(label=os.path.basename(p), xalign=0, ellipsize=3); h.pack_start(l, True, True, 0)
            h.pack_end(Gtk.Label(label=human(size)), False, False, 0)
            b = Gtk.Button(label=L("Show", "نمایش")); b.connect("clicked", lambda _b, p=p: spawn(["xdg-open", os.path.dirname(p)])); h.pack_end(b, False, False, 0)
            self.body.pack_start(h, False, False, 0)
        self.body.show_all()


from modules.settings_more import L as _L
NAMES = {"svc_health": _L("System health", "سلامت سیستم"), "svc_startup": _L("Startup programs", "برنامه‌های شروع"), "svc_logs": _L("Logs", "گزارش‌ها"), "svc_net": _L("Network check", "بررسی شبکه"), "svc_big": _L("What takes the space", "فضای دیسک")}
