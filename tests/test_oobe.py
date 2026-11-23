#!/usr/bin/python3
"""First-run welcome: server endpoints, settings written, markers removed, the page's language table complete."""
import json, os, re, sys, tempfile, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); C = os.path.join(HERE, "..", "config/includes.chroot_after_packages")
home = tempfile.mkdtemp()
os.environ.update(LMG_OOBE_WEB=C + "/usr/share/lmg/oobe", LMG_WALLS=C + "/usr/share/backgrounds/lmg", LMG_LOGO=C + "/usr/share/lmg/branding/logo-main.png",
                  LMG_OOBE_MOCK="1", LMG_USER_HOME=home)
sys.path.insert(0, C + "/usr/lib/lmg")
import oobe_server as O
os.makedirs(home + "/.config/lmg"); os.makedirs(home + "/.cache/lmg")
open(O.MARKER, "w").write("{}"); open(O.TRIES, "w").write("2")
done = []
srv = O.Server(on_done=lambda: done.append(1))
def get(p): return urllib.request.urlopen(srv.url + p).read()
def post(p, d, tok=None):
    r = urllib.request.Request(srv.url + p, json.dumps(d).encode(), {"X-Token": tok or srv.token, "Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(r))
page = get("").decode()
assert srv.token in page and "__TOKEN__" not in page
assert "LMG OS 2.0" in page
for n in O.WALL_NAMES:
    assert len(get("walls/%s.jpg" % n)) > 1000 and len(get("thumbs/%s.jpg" % n)) > 500, n
assert get("logo.png")[:4] == b"\x89PNG" and get("logo-start.png")[:4] == b"\x89PNG" and len(get("f/Exo2.ttf")) > 10000
assert json.loads(get("api/info"))["walls"] == O.WALL_NAMES
try: post("api/finish", {}, "wrong"); raise SystemExit("bad token accepted")
except urllib.error.HTTPError as e: assert e.code == 403
post("api/ready", {}); assert srv.ready
r = post("api/finish", {"lang": "tr", "fancy_animations": True, "light_mode": False, "sound_enabled": False, "sidebar_enabled": True, "wall": "lmg-aurora"})
assert r["ok"]
s = json.load(open(home + "/.config/lmg/settings.json"))
assert s["language"] == "en" and s["system_language"] == "tr" and s["fancy_animations"] is True and s["sound_enabled"] is False and s["wallpaper"] == "lmg-aurora", s
O.MOCK = False; O.finish_markers(home); O.MOCK = True
assert not os.path.exists(O.MARKER) and not os.path.exists(O.TRIES) and os.path.exists(home + "/.config/lmg/first-run-done")
r = post("api/finish", {"lang": "fa"}); assert json.load(open(home + "/.config/lmg/settings.json"))["language"] == "fa"
# the page lists every language the system can switch to, each with all 7 fields
langs = re.findall(r'\["([a-z]{2})","[^"]+","[^"]+","[^"]+","[^"]+","[^"]+","[^"]+"\]', page)
assert len(langs) >= 24 and langs[0] == "en" and langs[1] == "fa", langs
assert set(O.LOCALES) <= set(langs)
# fancy picom config exists and the autostart + marker are in place
assert os.path.exists(C + "/etc/skel/.config/picom/picom-fancy.conf")
assert os.path.exists(C + "/etc/skel/.config/lmg/oobe-pending") and os.path.exists(C + "/etc/xdg/autostart/lmg-oobe.desktop")
print("oobe ok:", len(langs), "languages")
sys.stdout.flush(); os._exit(0)
