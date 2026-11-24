"""LMG Driver, part 2: a device is plugged in -> find out what it is -> set it up. Printers: a print queue with the best driver that is already
on the computer (works offline); only when a driver has to be downloaded the user is asked once. Wi-Fi and Bluetooth adapters that need firmware
use the same path. The decisions are pure functions over the text of lpinfo / lpstat / udev, so they are tested with real samples."""
import json, os, re, subprocess, time, urllib.parse

EVENTS = "/var/lib/lmg/device-events"

MAKER_PKGS = {"hp": ["hplip"], "hewlett": ["hplip"], "epson": ["printer-driver-escpr", "printer-driver-gutenprint"],
              "brother": ["printer-driver-brlaser", "printer-driver-ptouch", "printer-driver-gutenprint"], "samsung": ["printer-driver-splix", "printer-driver-foo2zjs"],
              "xerox": ["printer-driver-splix", "printer-driver-foo2zjs"], "canon": ["printer-driver-gutenprint"], "lexmark": ["printer-driver-gutenprint"],
              "kyocera": ["printer-driver-gutenprint"], "ricoh": ["printer-driver-gutenprint", "printer-driver-foo2zjs"], "oki": ["printer-driver-oki", "printer-driver-foo2zjs"],
              "konica": ["printer-driver-gutenprint"], "dymo": ["printer-driver-dymo"], "zebra": ["printer-driver-gutenprint"], "pantum": ["printer-driver-gutenprint"]}
USB_FIRMWARE = {"8086": ["firmware-iwlwifi"], "0bda": ["firmware-realtek"], "0cf3": ["firmware-atheros"], "0489": ["firmware-atheros", "firmware-realtek"],
                "148f": ["firmware-misc-nonfree"], "0b05": ["firmware-misc-nonfree", "firmware-realtek"], "0a5c": ["firmware-brcm80211", "firmware-b43-installer"],
                "04ca": ["firmware-atheros", "firmware-realtek"], "13d3": ["firmware-atheros", "firmware-realtek"]}

# ---------- classify ----------
def classify(interfaces, name=""):
    """interfaces: udev ID_USB_INTERFACES like ':070102:ff0000:'. Returns printer / scanner / bluetooth / wifi / other."""
    classes = re.findall(r":([0-9a-f]{2})[0-9a-f]{4}", (interfaces or "").lower())
    if "07" in classes: return "printer"
    if "06" in classes: return "scanner"
    if "e0" in classes: return "bluetooth"
    if re.search(r"wireless|wlan|802\.11|wifi|wi-fi|network adapter", name or "", re.I): return "wifi"
    return "other"

# ---------- printers ----------
def usb_printers(lpinfo_v):
    """[(uri, make, model)] of the direct USB printers in `lpinfo -v` output."""
    out = []
    for ln in lpinfo_v.splitlines():
        m = re.match(r"direct\s+(usb://([^/\s]+)/([^?\s]+)\S*)", ln.strip())
        if m: out.append((m.group(1), urllib.parse.unquote(m.group(2)), urllib.parse.unquote(m.group(3))))
    return out

def configured_uris(lpstat_v):
    """URIs that already have a queue (`lpstat -v`: device for NAME: URI)."""
    return {m.group(1) for m in re.finditer(r"^device for [^:]+:\s*(\S+)", lpstat_v, re.M)}

def new_printers(lpinfo_v, lpstat_v):
    done = configured_uris(lpstat_v)
    return [p for p in usb_printers(lpinfo_v) if p[0].split("?")[0] not in {u.split("?")[0] for u in done}]

def tokens(s):
    return [t for t in re.split(r"[^a-z0-9]+", s.lower()) if t]

def best_ppd(make, model, lpinfo_m):
    """Pick the driver (ppd name) whose make-and-model text contains the most of the printer's model words. None if nothing fits well enough.
    lpinfo -m lines: 'drv:///hpcups.drv/hp-laserjet_p1102.ppd HP LaserJet P1102, hpcups 3.23'."""
    want = [t for t in tokens(model) if t not in tokens(make)] or tokens(model)
    if not want: return None
    best, best_score = None, 0.0
    for ln in lpinfo_m.splitlines():
        name, _, text = ln.strip().partition(" ")
        if not name or not text: continue
        have = set(tokens(text)); hit = sum(1 for t in want if t in have)
        score = hit / len(want)
        if make and tokens(make)[0] in have: score += 0.15
        if "foomatic" in name: score -= 0.05                       # native drivers first
        if "recommended" in text.lower(): score += 0.05
        if score > best_score: best, best_score = name, score
    return best if best_score >= 0.75 else None

def maker_packages(make):
    m = make.lower()
    for k, v in MAKER_PKGS.items():
        if k in m: return list(v)
    return []

def queue_name(make, model):
    return re.sub(r"[^A-Za-z0-9_]+", "_", ("%s %s" % (make, model)).strip()).strip("_")[:40] or "Printer"

def plan_printer(make, model, lpinfo_m, installed, available=None):
    """What to do with a new USB printer. Returns {action: queue|download|generic, ppd, packages}. 'queue' needs nothing from the internet."""
    ppd = best_ppd(make, model, lpinfo_m)
    if ppd: return {"action": "queue", "ppd": ppd, "packages": []}
    need = [p for p in maker_packages(make) if p not in installed and (available is None or p in available)]
    if need: return {"action": "download", "ppd": None, "packages": need}
    return {"action": "generic", "ppd": "drv:///sample.drv/generic.ppd", "packages": []}

# ---------- firmware ----------
def plan_usb_firmware(kind, vendor, installed):
    pk = USB_FIRMWARE.get((vendor or "").lower(), []) if kind in ("wifi", "bluetooth") else []
    need = [p for p in pk if p not in installed]
    return {"action": "download" if need else "none", "packages": need}

# ---------- events (for the notification in the user's session) ----------
def write_event(ev, base=EVENTS):
    os.makedirs(base, mode=0o755, exist_ok=True)
    ev = dict(ev, id="%d-%s" % (int(time.time() * 1000), re.sub(r"\W+", "", ev.get("name", "dev"))[:20]), time=int(time.time()))
    tmp = os.path.join(base, ev["id"] + ".new")
    with open(tmp, "w") as f: json.dump(ev, f)
    os.chmod(tmp, 0o644); os.replace(tmp, os.path.join(base, ev["id"] + ".json"))
    prune(base)
    return ev

def prune(base=EVENTS, keep=30):
    fs = sorted(f for f in os.listdir(base) if f.endswith(".json"))
    for f in fs[:-keep]:
        try: os.remove(os.path.join(base, f))
        except OSError: pass

def read_events(base=EVENTS):
    out = []
    try:
        for f in sorted(os.listdir(base)):
            if f.endswith(".json"):
                try: out.append(json.load(open(os.path.join(base, f))))
                except Exception: pass
    except OSError: pass
    return out

def should_ask(ev, asked, now=None):
    """Ask the user once per device model; never again after an answer; only events from the last hour (not stale ones after a restart)."""
    now = now or time.time()
    return ev.get("action") == "download" and ev.get("key") not in asked and now - ev.get("time", 0) < 3600

# ---------- the root side: act on a plugged device ----------
def run(cmd, **kw):
    try: return subprocess.run(cmd, capture_output=True, text=True, timeout=kw.pop("timeout", 60), **kw)
    except Exception as e:
        class R: returncode, stdout, stderr = 1, "", str(e)
        return R

def installed_set():
    out = run(["dpkg-query", "-W", "-f=${Package} ${Status}\n"]).stdout
    return {l.split()[0] for l in out.splitlines() if l.endswith("install ok installed")}

def handle_printer(base=EVENTS):
    """Make queues for printers that have none yet. Returns the events written."""
    evs = []
    run(["systemctl", "start", "cups.service"], timeout=30); time.sleep(2)          # ipp-usb / cups need a moment after the plug
    lpv = run(["lpinfo", "-v"], timeout=90).stdout; lps = run(["lpstat", "-v"]).stdout
    inst = installed_set()
    for uri, make, model in new_printers(lpv, lps):
        pl = plan_printer(make, model, run(["lpinfo", "-m"], timeout=120).stdout, inst, available_set(maker_packages(make)))
        name = queue_name(make, model); key = "printer:" + make.lower() + ":" + model.lower()
        base_ev = {"kind": "printer", "name": "%s %s" % (make, model), "key": key, "uri": uri, "queue": name, "packages": pl["packages"], "ppd": pl["ppd"]}
        if pl["action"] == "download":
            # a working generic queue now; a better driver if the user agrees to the download
            ok = lpadmin(name, uri, "drv:///sample.drv/generic.ppd")
            evs.append(write_event(dict(base_ev, action="download", status="generic" if ok else "failed"), base)); continue
        ok = lpadmin(name, uri, pl["ppd"])
        evs.append(write_event(dict(base_ev, action="queue", status="ready" if ok else "failed"), base))
    return evs

def lpadmin(name, uri, ppd):
    if run(["lpadmin", "-p", name, "-E", "-v", uri, "-m", ppd]).returncode != 0: return False
    if "no system default" in run(["lpstat", "-d"]).stdout: run(["lpadmin", "-d", name])
    return True

def available_set(pkgs):
    """Packages from the list that the package sources really offer (a missing one would make the whole install fail)."""
    ok = set()
    for p in pkgs:
        out = run(["apt-cache", "policy", p]).stdout
        if "Candidate:" in out and "(none)" not in out.split("Candidate:")[1].split("\n")[0]: ok.add(p)
    return ok

def handle_firmware(kind, vendor, name, base=EVENTS):
    pl = plan_usb_firmware(kind, vendor, installed_set())
    pl["packages"] = [p for p in pl["packages"] if p in available_set(pl["packages"])]
    if not pl["packages"]: return []
    return [write_event({"kind": kind, "name": name, "key": "%s:%s" % (kind, vendor), "action": "download", "packages": pl["packages"], "status": "needs-firmware"}, base)]

def install_event(ev):
    """After the user said yes: install the packages, then redo the queue with the real driver for printers. Returns (ok, message)."""
    pk = [p for p in ev.get("packages", []) if re.fullmatch(r"[a-z0-9][a-z0-9+.\-]+", p)]
    r = run(["apt-get", "install", "-y", "--no-install-recommends"] + pk, timeout=1800, env=dict(os.environ, DEBIAN_FRONTEND="noninteractive"))
    if r.returncode != 0: return False, "apt-get failed: " + (r.stderr or r.stdout)[-200:]
    if ev.get("kind") == "printer":
        ppd = best_ppd(ev["name"].split()[0], " ".join(ev["name"].split()[1:]), run(["lpinfo", "-m"], timeout=120).stdout)
        if ppd: lpadmin(ev["queue"], ev["uri"], ppd)
    return True, "ok"
