"""LMG Store backend + server against a fake Flathub that replays real API answers (tests/fixtures/flathub)."""
import json, os, sys, tempfile, threading, time, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
FX = os.path.join(os.path.dirname(__file__), "fixtures", "flathub")
home = tempfile.mkdtemp(); desk = os.path.join(home, "Desktop")
os.environ.update(LMG_USER_HOME=home, LMG_DESKTOP_DIR=desk, LMG_STORE_MOCK="1", LMG_STORE_CACHE=os.path.join(home, "c"))
sys.path.insert(0, "config/includes.chroot_after_packages/usr/lib/lmg")
def fx(n): return open(os.path.join(FX, n), "rb").read()
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _s(self, b): self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        p = self.path.split("?")[0]
        if p.startswith("/api/v2/appstream/"): return self._s(fx("appstream-vlc.json"))
        if p.startswith("/api/v2/summary/"): return self._s(fx("summary-vlc.json"))
        if p.startswith("/api/v2/collection/category/"): return self._s(fx("cat-game.json"))
        if p.endswith("/popular"): return self._s(fx("popular.json"))
        if p.endswith("/trending"): return self._s(fx("trending.json"))
        if p.endswith("/recently-updated"): return self._s(fx("recent.json"))
        self.send_response(404); self.end_headers()
    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length", 0))); self._s(fx("search.json"))
fake = ThreadingHTTPServer(("127.0.0.1", 0), H); threading.Thread(target=fake.serve_forever, daemon=True).start()
os.environ["LMG_FLATHUB"] = "http://127.0.0.1:%d/api/v2" % fake.server_address[1]
import store_backend as B, store_server as S

pop = B.flathub_list("popular", 1, 3)
assert len(pop) == 3 and pop[0]["src"] == "flatpak" and pop[0]["id"].count(".") >= 2 and pop[0]["icon"].startswith("https://") and pop[0]["name"], pop[0]
assert B.flathub_list(category="Game")[0]["cats"] == ["game"]
d = B.flathub_detail("org.videolan.VLC")
assert d["name"] == "VLC" and d["dev"].startswith("VideoLAN") and d["license"] == "GPL-2.0+" and d["version"] == "3.0.24" and d["home"].startswith("https://www.videolan.org")
assert d["download"] == 57883271 and d["installed_size"] == 149611520 and B.human(d["download"]) == "55.2 MB", (d["download"], B.human(d["download"]))
assert len(d["shots"]) >= 2 and d["shots"][0]["src"].endswith("image-1_orig.png"), d["shots"][:1]       # the biggest size is picked
assert d["description"].startswith("<p>") and "<script" not in d["description"]
assert B.clean_html('<p onclick="x()">a <b>b</b><script>alert(1)</script><a href="x">l</a></p>') == "<p>a <b>b</b>alert(1)l</p>"
assert len(B.flathub_search("video")) >= 1
# disk cache: with the fake server gone the last answers still come back
fake.shutdown(); fake.server_close()   # same URL, nobody answers
assert B.flathub_detail("org.videolan.VLC")["name"] == "VLC", "offline cache"
# images: only https from known hosts
assert B.fetch_image("http://dl.flathub.org/x.png") == (None, None) and B.fetch_image("https://evil.example.com/x.png") == (None, None)
# commands are built only for sane ids
_c = B.build_cmd("install", "flatpak", "org.videolan.VLC"); assert _c[0] in ("sh", "script") and "flathub org.videolan.VLC" in " ".join(_c)
assert B.build_cmd("install", "flatpak", "x; rm -rf /") is None and B.build_cmd("install", "apt", "Bad Name") is None and B.build_cmd("remove", "flatpak", "a.b.C")[:3] == ["flatpak", "uninstall", "--user"]
assert B.build_cmd("install", "apt", "vlc")[-2:] == ["pkg-install", "vlc"]
# desktop shortcut: found in the flatpak exports and copied to the desktop, removed again with the app
ex = os.path.join(home, ".local/share/flatpak/exports/share/applications"); os.makedirs(ex)
open(os.path.join(ex, "org.videolan.VLC.desktop"), "w").write("[Desktop Entry]\nType=Application\nName=VLC\nExec=flatpak run org.videolan.VLC\nIcon=org.videolan.VLC\n")
j = B.start_job("install", "flatpak", "org.videolan.VLC", {"name": "VLC", "icon": "", "summary": "x"})
for _ in range(60):
    if B.job_info(j.id)["state"] != "running": break
    time.sleep(0.1)
assert B.job_info(j.id)["state"] == "done" and B.job_info(j.id)["pct"] == 100
sc = os.path.join(desk, "org.videolan.VLC.desktop"); assert os.path.exists(sc) and os.access(sc, os.X_OK), "no desktop shortcut"
assert B.load_state()["flatpak:org.videolan.VLC"]["shortcut"] == sc
j = B.start_job("remove", "flatpak", "org.videolan.VLC")
for _ in range(60):
    if B.job_info(j.id)["state"] != "running": break
    time.sleep(0.1)
assert not os.path.exists(sc) and "flatpak:org.videolan.VLC" not in B.load_state(), "shortcut or state left behind"
# the HTTP server: token on writes, token inside the page
s = S.Server(); base = s.url.rstrip("/")
page = urllib.request.urlopen(base + "/").read().decode() if os.path.exists(S.WEB + "/index.html") else ""
S.WEB = "config/includes.chroot_after_packages/usr/share/lmg/store"
page = urllib.request.urlopen(base + "/").read().decode(); assert s.token in page and "__TOKEN__" not in page
try: urllib.request.urlopen(urllib.request.Request(base + "/api/install", data=b"{}", method="POST")); assert False
except urllib.error.HTTPError as e: assert e.code == 403
info = json.load(urllib.request.urlopen(base + "/api/info")); assert info["lang"] in ("en", "fa") and info["mock"]
assert info["asked"] is False, "first start must ask for the language"
req = urllib.request.Request(base + "/api/lang", data=b'{"lang": "fa"}', method="POST", headers={"X-Token": s.token}); assert json.load(urllib.request.urlopen(req))["ok"]
info = json.load(urllib.request.urlopen(base + "/api/info")); assert info["lang"] == "fa" and info["asked"] is True
w = json.load(urllib.request.urlopen(base + "/api/windows")); assert len(w) >= 10 and w[0]["src"] == "windows"
s.stop()
print("store ok")
