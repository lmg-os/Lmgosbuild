"""LMG OS installer: the small local web server behind the installer pages (no GTK in here, so it can be tested anywhere)."""
import json, os, secrets, threading, time
from urllib.parse import urlparse, parse_qs
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import setup_engine as E

WEB = os.environ.get("LMG_SETUP_WEB", "/usr/share/lmg/setup-ui")
FONTS = os.environ.get("LMG_SETUP_FONTS", "/usr/share/lmg/oobe/fonts")
LOGO = os.environ.get("LMG_LOGO", "/usr/share/lmg/branding/logo-main.png")
WALL = os.environ.get("LMG_SETUP_WALL", "/usr/share/backgrounds/lmg/lmg-aurora.jpg")
MOCK = os.environ.get("LMG_SETUP_MOCK") == "1"          # screenshots / tests of the pages: never touches a disk
_KEYS = {"disk", "encrypt", "luks_pass", "hostname", "username", "fullname", "password", "lang", "locale", "timezone", "layout", "choices",
         "mode", "shrink_dev", "lmg_size", "free_start", "free_end", "plan", "dev", "net"}


def hw():
    ram = cpu = ""
    try: ram = "%.1f GB" % (int([l for l in open("/proc/meminfo") if l.startswith("MemTotal")][0].split()[1]) / 1048576.0)
    except Exception: pass
    try: cpu = [l.split(":", 1)[1].strip() for l in open("/proc/cpuinfo") if l.startswith("model name")][0]
    except Exception: pass
    return ram, cpu


def open_repair():
    """The installer page's "Repair" card: opens LMG Repair on the live desktop (this server runs as root on the live user's screen)."""
    import pwd, subprocess
    try: u = pwd.getpwuid(1000)
    except KeyError: u = pwd.getpwuid(0)
    env = dict(os.environ, DISPLAY=os.environ.get("DISPLAY", ":0"), XAUTHORITY=os.environ.get("XAUTHORITY", u.pw_dir + "/.Xauthority"), HOME=u.pw_dir)
    subprocess.Popen(["/usr/bin/python3", "/usr/lib/lmg/lmg_repair.py"], env=env)

class State:
    def __init__(self):
        self.pct = 0; self.key = ""; self.text = ""; self.running = False; self.done = False; self.ok = False; self.error = ""


class Server:
    def __init__(self, on_ready=None):
        self.token = secrets.token_urlsafe(12); self.ready = False; self.on_ready = on_ready; self.state = State()
        srv = self
        class H(BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def _send(self, code, body, ctype="application/json"):
                if isinstance(body, (dict, list)): body = json.dumps(body).encode()
                self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store"); self.end_headers(); self.wfile.write(body)
            def _file(self, path, ctype):
                try: data = open(path, "rb").read()
                except OSError: return self._send(404, b"", "text/plain")
                self._send(200, data, ctype)
            def do_GET(self):
                p = self.path.split("?")[0]; q = parse_qs(urlparse(self.path).query)
                if p == "/":
                    try: html = open(os.path.join(WEB, "index.html"), encoding="utf-8").read().replace("__TOKEN__", srv.token)
                    except OSError: return self._send(404, b"", "text/plain")
                    return self._send(200, html.encode(), "text/html; charset=utf-8")
                if p == "/logo.png": return self._file(LOGO, "image/png")
                if p == "/wall.jpg": return self._file(WALL, "image/jpeg")
                if p.startswith("/f/"): return self._file(os.path.join(FONTS, os.path.basename(p)), "font/ttf")
                if p == "/api/info":
                    ram, cpu = hw()
                    return self._send(200, {"uefi": E.is_uefi(), "ram": ram, "cpu": cpu, "mock": MOCK, "timezones": E.timezones(), "version": _version(), "fs": _fs(), "kiosk": os.path.exists("/etc/lmg-variant"), "variant": (open("/etc/lmg-variant").read().strip() if os.path.exists("/etc/lmg-variant") else "full")})
                if p == "/api/layout":
                    dev = (q.get("disk") or [""])[0]
                    if MOCK: return self._send(200, _mock_layout(dev))
                    if dev not in [d["dev"] for d in E.list_disks()]: return self._send(200, {"error": "unknown disk"})
                    import setup_disk as D
                    return self._send(200, D.layout(dev))
                if p == "/api/installs":
                    if MOCK: return self._send(200, {"installs": [{"dev": "/dev/sda3", "version": "1.1", "host": "lmg-pc", "size": "40G", "new": "1.2", "newer": True}], "encrypted": []})
                    import setup_upgrade as U
                    return self._send(200, {"installs": U.find_installs(), "encrypted": U.encrypted()})
                if p == "/api/net":
                    base = (q.get("base") or [""])[0].strip().rstrip("/")
                    if MOCK:
                        return self._send(200, {"online": True, "base": base or "https://github.com/mineswordteam/lmgos_download/releases/latest/download",
                                                "info": {"version": "1.2", "base_size": 1310000000, "base_raw": 3900000000, "layers": {"wine": {"label": "Wine and Windows apps", "label_fa": "Wine و برنامه‌های ویندوز", "desc": "Run Windows programs and games.", "desc_fa": "اجرای برنامه‌ها و بازی‌های ویندوز.", "default": True, "size": 420000000, "raw": 1300000000}}}})
                    import setup_net as N
                    base = base or N.default_base()
                    if not N.online(base): return self._send(200, {"online": False, "base": base})
                    try: return self._send(200, {"online": True, "base": base, "info": N.summary(N.fetch_manifest(base))})
                    except Exception as e: return self._send(200, {"online": True, "base": base, "error": str(e)})
                if p == "/api/wifi":
                    if MOCK: return self._send(200, {"nets": [{"ssid": "Home-WiFi", "signal": 80, "secure": True}, {"ssid": "Cafe", "signal": 50, "secure": False}]})
                    r = E.run(["nmcli", "-t", "-f", "SSID,SIGNAL,SECURITY", "dev", "wifi", "list", "--rescan", "auto"], check=False, timeout=30)
                    nets = {}
                    for line in r.stdout.splitlines():
                        f = line.rsplit(":", 2)
                        if len(f) == 3 and f[0]:
                            nets[f[0]] = {"ssid": f[0].replace("\\:", ":"), "signal": int(f[1] or 0), "secure": bool(f[2].strip())}
                    return self._send(200, {"nets": sorted(nets.values(), key=lambda n: -n["signal"])})
                if p == "/api/disks":
                    if MOCK:
                        return self._send(200, [{"dev": "/dev/nvme0n1", "size": 512110190592, "model": "Samsung SSD 970", "removable": False, "tran": "nvme", "ssd": True, "found": ["Windows"], "parts": 4},
                                                {"dev": "/dev/sda", "size": 1000204886016, "model": "WDC WD10EZEX", "removable": False, "tran": "sata", "ssd": False, "found": [], "parts": 0}])
                    return self._send(200, E.list_disks())
                if p == "/api/status":
                    s = srv.state
                    return self._send(200, {"pct": s.pct, "key": s.key, "text": s.text, "running": s.running, "done": s.done, "ok": s.ok, "error": s.error})
                if p == "/api/log":
                    try: tail = open(E.LOG, encoding="utf-8", errors="replace").read()[-6000:]
                    except OSError: tail = ""
                    return self._send(200, {"log": tail})
                self._send(404, b"", "text/plain")
            def do_POST(self):
                if self.headers.get("X-Token") != srv.token: return self._send(403, {"ok": False})
                n = int(self.headers.get("Content-Length", 0) or 0)
                try: d = json.loads(self.rfile.read(n) or b"{}")
                except Exception: d = {}
                p = self.path.split("?")[0]
                if p == "/api/ready":
                    srv.ready = True
                    if srv.on_ready: srv.on_ready()
                    return self._send(200, {"ok": True})
                if p == "/api/unlock":
                    if MOCK: return self._send(200, {"opened": 1})
                    import setup_upgrade as U
                    return self._send(200, {"opened": U.unlock(str(d.get("pass", "")))})
                if p == "/api/wifi":
                    if MOCK: return self._send(200, {"ok": True})
                    cmd = ["nmcli", "dev", "wifi", "connect", str(d.get("ssid", ""))] + (["password", str(d["pass"])] if d.get("pass") else [])
                    r = E.run(cmd, check=False, timeout=60)
                    return self._send(200, {"ok": r.returncode == 0, "error": (r.stdout + r.stderr).strip()[-200:]})
                if p == "/api/validate":
                    cfg = {k: v for k, v in d.items() if k in _KEYS}
                    errs = E.validate(cfg) if not MOCK else []
                    return self._send(200, {"errors": [{"field": f, "msg": m} for f, m in errs]})
                if p == "/api/install":
                    if srv.state.running: return self._send(200, {"ok": False, "error": "already running"})
                    cfg = {k: v for k, v in d.items() if k in _KEYS}          # only known keys: the page cannot switch the safety checks off
                    errs = E.validate(cfg) if not MOCK else []
                    if errs: return self._send(200, {"ok": False, "error": "; ".join("%s: %s" % e for e in errs)})
                    srv.start(cfg)
                    return self._send(200, {"ok": True})
                if p == "/api/repair":
                    self._send(200, {"ok": True})
                    if not MOCK: threading.Thread(target=open_repair, daemon=True).start()
                    return
                if p == "/api/reboot":
                    self._send(200, {"ok": True})
                    if not MOCK: threading.Timer(0.8, lambda: E.run(["systemctl", "reboot"], check=False)).start()
                    return
                if p == "/api/poweroff":
                    self._send(200, {"ok": True})
                    if not MOCK: threading.Timer(0.8, lambda: E.run(["systemctl", "poweroff"], check=False)).start()
                    return
                self._send(404, {"ok": False})
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.port = self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def start(self, cfg):
        st = self.state; st.running = True; st.done = False; st.ok = False; st.error = ""; st.pct = 0
        def prog(pct, key, text): st.pct = pct; st.key = key; st.text = text
        def work():
            if MOCK:                                    # the pages can be shown and tried without any disk
                for i in range(0, 101, 4):
                    prog(i, ("partition", "format", "copy", "copy", "configure", "initramfs", "bootloader")[min(i // 15, 6)], ""); time.sleep(0.35)
                st.ok = True
            else:
                st.ok, st.error = E.install(cfg, prog)
            st.running = False; st.done = True
        threading.Thread(target=work, daemon=True).start()

    @property
    def url(self): return "http://127.0.0.1:%d/" % self.port
    def stop(self): self.httpd.shutdown()


def _fs():
    try:
        import setup_disk as D
        return D.fs_available()
    except Exception:
        return ["ext4", "fat32", "swap"]


def _mock_layout(dev):
    G = 1024 ** 3; M = 1024 ** 2
    if dev == "/dev/sda":
        return {"dev": dev, "table": "gpt", "sector": 512, "parts": [{"kind": "free", "start": M, "end": 1000 * G, "size": 1000 * G - M}]}
    P = lambda n, s, sz, fs, **k: dict({"kind": "part", "dev": "/dev/nvme0n1p%d" % n, "num": n, "start": s, "end": s + sz - 1, "size": sz, "fs": fs, "label": "", "esp": False, "bios_grub": False, "os": "", "used": None, "min": None, "can_shrink": False, "why": "", "flags": []}, **k)
    return {"dev": dev, "table": "gpt", "sector": 512, "parts": [
        P(1, M, 260 * M, "fat32", esp=True, os="Windows Boot Manager", label="EFI"),
        P(2, 261 * M, 16 * M, "none"),
        P(3, 277 * M, 300 * G, "ntfs", os="Windows", label="Windows", used=120 * G, min=135 * G, can_shrink=True),
        {"kind": "free", "start": 300 * G + 277 * M, "end": 301 * G, "size": G - 277 * M},
        P(4, 301 * G, 1 * G, "ntfs", os="", label="Recovery"),
        {"kind": "free", "start": 302 * G, "end": 511 * G, "size": 209 * G}]}


def _version():
    try:
        import lmgcommon
        return lmgcommon.VERSION
    except Exception:
        return ""
