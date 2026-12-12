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

# ---------- any device: what is it, does it have a driver, what is missing ----------
# Files the kernel asked for and did not find ("Direct firmware load for X failed") -> the Debian package that holds them.
FIRMWARE_PREFIX = [("iwlwifi", "firmware-iwlwifi"), ("rtl_nic/", "firmware-realtek"), ("rtlwifi/", "firmware-realtek"), ("rtw88/", "firmware-realtek"), ("rtw89/", "firmware-realtek"),
                   ("rtl_bt/", "firmware-realtek"), ("rtl8", "firmware-realtek"), ("ath9k_htc/", "firmware-atheros"), ("ath10k/", "firmware-atheros"), ("ath11k/", "firmware-atheros"),
                   ("ath12k/", "firmware-atheros"), ("ath3k", "firmware-atheros"), ("htc_", "firmware-atheros"), ("qca/", "firmware-atheros"), ("brcm/", "firmware-brcm80211"),
                   ("b43", "firmware-b43-installer"), ("amdgpu/", "firmware-amd-graphics"), ("radeon/", "firmware-amd-graphics"), ("mediatek/", "firmware-mediatek"),
                   ("mt76", "firmware-mediatek"), ("mrvl/", "firmware-libertas"), ("libertas/", "firmware-libertas"), ("intel/ibt-", "firmware-intel-misc"),
                   ("i915/", "firmware-intel-graphics"), ("intel/", "firmware-intel-misc"), ("bnx2", "firmware-bnx2"), ("tigon/", "firmware-misc-nonfree"),
                   ("nvidia/", "firmware-nvidia-graphics"), ("cxgb", "firmware-misc-nonfree"), ("ti-connectivity/", "firmware-ti-connectivity"), ("dvb-", "firmware-misc-nonfree"),
                   ("rt2", "firmware-ralink"), ("rt3", "firmware-ralink"), ("rt61", "firmware-ralink"), ("rt73", "firmware-ralink"), ("rtl_", "firmware-realtek")]

def firmware_from_log(text):
    """Kernel messages -> sorted list of firmware packages for the files that were missing."""
    pk = set()
    for m in re.finditer(r"(?:Direct firmware load for|firmware: failed to load|Failed to load firmware|firmware load for) ([\w./+\-]+)", text):
        f = m.group(1)
        for pre, pkg in FIRMWARE_PREFIX:
            if f.startswith(pre):
                pk.add(pkg); break
    return sorted(pk)

# vendor/product (or class) -> packages that give the device its function. (vendor, product or None)
VENDOR_PKGS = {("12d1", None): ["usb-modeswitch", "modemmanager"], ("19d2", None): ["usb-modeswitch", "modemmanager"],
               ("1199", None): ["modemmanager"], ("05c6", None): ["usb-modeswitch", "modemmanager"], ("2c7c", None): ["modemmanager"], ("1e0e", None): ["modemmanager", "usb-modeswitch"],
               ("138a", None): ["fprintd", "libpam-fprintd"], ("06cb", None): ["fprintd", "libpam-fprintd"], ("27c6", None): ["fprintd", "libpam-fprintd"], ("147e", None): ["fprintd", "libpam-fprintd"],
               ("0bda", "2838"): ["rtl-sdr"], ("0bda", "2832"): ["rtl-sdr"], ("256f", None): ["spacenavd"],
               ("1050", None): ["libu2f-udev"], ("20a0", None): ["libu2f-udev"], ("0451", "bef3"): ["libu2f-udev"]}
CLASS_PKGS = {"0b": ["pcscd", "libccid"], "06": ["sane-utils", "libsane1"], "ff": []}

def class_packages(vendor, product, interfaces):
    """Packages a plugged USB device needs because of what it is."""
    vendor, product = (vendor or "").lower(), (product or "").lower()
    pk = list(VENDOR_PKGS.get((vendor, product)) or VENDOR_PKGS.get((vendor, None)) or [])
    for c in re.findall(r":([0-9a-f]{2})[0-9a-f]{4}", (interfaces or "").lower()):
        for x in CLASS_PKGS.get(c, []):
            if x not in pk: pk.append(x)
    return pk

def log_for_device(text, dev):
    """Only the kernel lines that are about THIS device ('usb 1-2: ...' or its vendor:product) - the whole log belongs to nobody in particular."""
    bus = os.path.basename(dev.get("path", "") or "")
    vp = "%s:%s" % (dev.get("vendor", ""), dev.get("product", ""))
    keys = [k for k in (("usb %s:" % bus) if bus else "", ("usb %s " % bus) if bus else "", vp) if k]
    return "\n".join(l for l in (text or "").splitlines() if any(k in l for k in keys))

# devices the system always handles by itself: when their driver is bound nothing more is needed
SELF_CLASSES = {"03", "08", "01", "0e", "09", "e0", "02", "0a", "11", "03"}   # HID (mouse, keyboard, tablet), storage, audio, video, hub, bluetooth, cdc, ...

def plan_device(dev, installed, available, log_text="", lookup=()):
    """dev: {kind, vendor, product, interfaces, has_driver}. Returns {action: none|download, packages, why}.
    A device with a working driver (mouse, keyboard, tablet, disk, camera, headset) is left alone unless the kernel itself said something is missing
    for THIS device (log_text must already be limited to it). A device with NO driver gets the packages its class/vendor needs, and Debian's hardware list."""
    why, pk = [], []
    def add(items, reason):
        for p in items:
            if p not in pk and p not in installed and p in available: pk.append(p); why.append(reason)
    classes = set(re.findall(r":([0-9a-f]{2})[0-9a-f]{4}", (dev.get("interfaces") or "").lower()))
    fw = firmware_from_log(log_text)
    add(fw, "firmware")
    if dev.get("kind") in ("wifi", "bluetooth") and (not dev.get("has_driver") or fw): add(USB_FIRMWARE.get((dev.get("vendor") or "").lower(), []), "firmware")
    if not dev.get("has_driver") and not (classes and classes <= SELF_CLASSES and dev.get("has_driver")):
        add(class_packages(dev.get("vendor"), dev.get("product"), dev.get("interfaces")), "function")
        add(lookup, "hardware list")
    elif dev.get("has_driver"):
        # a driver is bound: only special function packages (modem, smart card, scanner, security key) can still be missing
        if classes & {"0b", "06"} or (dev.get("vendor"), None) in VENDOR_PKGS: add(class_packages(dev.get("vendor"), dev.get("product"), dev.get("interfaces")), "function")
    return {"action": "download" if pk else "none", "packages": pk, "why": why}

def usb_devices(root="/sys/bus/usb/devices"):
    """[{vendor, product, name, interfaces, has_driver, path}] of the USB devices that are plugged in (hubs and root ports left out)."""
    out = []
    try: names = sorted(os.listdir(root))
    except OSError: return out
    def rd(p):
        try: return open(p).read().strip()
        except OSError: return ""
    for n in names:
        if ":" in n or n.startswith("usb"): continue
        d = os.path.join(root, n); v, p = rd(d + "/idVendor"), rd(d + "/idProduct")
        if not v or rd(d + "/bDeviceClass") == "09": continue                     # a hub
        ifs, drv = "", False
        for i in sorted(os.listdir(d)):
            if i.startswith(n + ":"):
                ifs += ":%s%s%s" % (rd("%s/%s/bInterfaceClass" % (d, i)), rd("%s/%s/bInterfaceSubClass" % (d, i)), rd("%s/%s/bInterfaceProtocol" % (d, i)))
                if os.path.exists("%s/%s/driver" % (d, i)): drv = True
        name = (rd(d + "/manufacturer") + " " + rd(d + "/product")).strip()
        out.append({"vendor": v, "product": p, "name": name or "%s:%s" % (v, p), "interfaces": ifs + ":" if ifs else "", "has_driver": drv, "path": d})
    return out

def lookup_isenkram():
    """Debian's own hardware -> package list (isenkram), when installed. Returns a list of package names."""
    if not os.path.exists("/usr/bin/isenkram-lookup"): return []
    return [l.strip() for l in run(["isenkram-lookup"], timeout=60).stdout.splitlines() if re.fullmatch(r"[a-z0-9][a-z0-9+.\-]+", l.strip())]

def handle_devices(only=None, base=None):
    """Look at the plugged-in devices (or one of them) and write an event for each that needs packages. Printers get their queue first."""
    base = base or EVENTS; evs = []
    recent = {e.get("key") for e in read_events(base) if time.time() - e.get("time", 0) < 600}
    inst = installed_set(); log = run(["journalctl", "-k", "-b", "--no-pager", "-q"], timeout=30).stdout or run(["dmesg"]).stdout
    iseg = lookup_isenkram()
    for dev in usb_devices():
        if only and dev["path"] != only: continue
        kind = classify(dev["interfaces"], dev["name"])
        if kind == "printer": continue                                             # handled by handle_printer
        dl = log_for_device(log, dev)
        pl = plan_device(dict(dev, kind=kind), inst, available_set(class_packages(dev["vendor"], dev["product"], dev["interfaces"]) + firmware_from_log(dl) + USB_FIRMWARE.get(dev["vendor"], []) + ([] if dev["has_driver"] else iseg)), dl, iseg)
        if pl["action"] == "download" and "%s:%s:%s" % (kind, dev["vendor"], dev["product"]) not in recent:
            evs.append(write_event({"kind": kind, "name": dev["name"], "key": "%s:%s:%s" % (kind, dev["vendor"], dev["product"]), "action": "download", "packages": pl["packages"], "status": "needs-driver"}, base))
    if not only:
        for dev in pci_devices():
            pk = plan_pci(dev, inst, available_set(pci_candidates(dev) + iseg))
            if pk and "pci:%s:%s" % (dev["vendor"], dev["device"]) not in recent:
                evs.append(write_event({"kind": "pci", "name": dev["name"], "key": "pci:%s:%s" % (dev["vendor"], dev["device"]), "action": "download", "packages": pk, "status": "needs-driver"}, base))
    fw = [p for p in firmware_from_log(log) if p not in inst and p in available_set(firmware_from_log(log))]
    if fw and not only and not any(set(fw) <= set(e["packages"]) for e in evs) and "firmware:" + ",".join(fw) not in recent:
        evs.append(write_event({"kind": "firmware", "name": "Hardware firmware", "key": "firmware:" + ",".join(fw), "action": "download", "packages": fw, "status": "needs-firmware"}, base))
    return evs

# ---------- PCI devices (graphics, Wi-Fi, network, sound) ----------
PCI_SKIP = {"0600", "0601", "0604", "0605", "0680", "0c03", "0c05", "0c80", "0805", "1101", "1180", "0b40", "0700", "0780", "1000", "1080"}   # bridges, buses, controllers the kernel needs nothing extra for
PCI_PKGS = {("10ec", "0200"): ["firmware-realtek", "r8168-dkms"], ("14e4", "0280"): ["firmware-brcm80211", "broadcom-sta-dkms"], ("14e4", "0200"): ["firmware-bnx2", "firmware-misc-nonfree"],
            ("8086", "0280"): ["firmware-iwlwifi"], ("168c", "0280"): ["firmware-atheros"], ("10ec", "0280"): ["firmware-realtek"], ("14c3", "0280"): ["firmware-mediatek"],
            ("10de", "0300"): ["nvidia-driver", "firmware-misc-nonfree"], ("10de", "0302"): ["nvidia-driver"], ("1002", "0300"): ["firmware-amd-graphics"],
            ("8086", "0403"): ["firmware-sof-signed"], ("1022", "0403"): ["firmware-sof-signed"], ("8086", "0200"): ["firmware-intel-misc"]}

def pci_devices(text=None):
    """[{slot, cls, vendor, device, name, driver}] from `lspci -nnk`; only devices that could need something (no bridges / buses)."""
    out, cur = [], None
    for line in (text if text is not None else run(["lspci", "-nnk"], timeout=30).stdout).splitlines():
        if line and not line[0].isspace():
            m = re.match(r"^(\S+)\s+.+?\s+\[([0-9a-f]{4})\]:\s+(.*?)\s+\[([0-9a-f]{4}):([0-9a-f]{4})\]", line)
            cur = {"slot": m.group(1), "cls": m.group(2), "vendor": m.group(4), "device": m.group(5), "name": m.group(3), "driver": ""} if m and m.group(2) not in PCI_SKIP else None
            if cur: out.append(cur)
        elif cur is not None and "Kernel driver in use:" in line: cur["driver"] = line.split(":", 1)[1].strip()
    return out

def pci_candidates(dev): return PCI_PKGS.get((dev["vendor"], dev["cls"]), [])

def plan_pci(dev, installed, available):
    """A PCI device that has no driver in use (and only that) -> the packages that usually give it one. A card with a driver is never bothered."""
    if dev.get("driver"): return []
    return [p for p in pci_candidates(dev) if p not in installed and p in available]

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

# ---------- printers that speak IPP over USB (driverless, via ipp-usb) ----------
def ipp_request(uri):
    """Binary IPP Get-Printer-Attributes body asking for the make-and-model."""
    def attr(tag, name, val): return bytes([tag]) + len(name).to_bytes(2, "big") + name.encode() + len(val).to_bytes(2, "big") + val.encode()
    return (b"\x01\x01\x00\x0b\x00\x00\x00\x01\x01" + attr(0x47, "attributes-charset", "utf-8") + attr(0x48, "attributes-natural-language", "en")
            + bytes([0x45]) + len("printer-uri").to_bytes(2, "big") + b"printer-uri" + len(uri).to_bytes(2, "big") + uri.encode()
            + b"\x44" + len("requested-attributes").to_bytes(2, "big") + b"requested-attributes" + len("printer-make-and-model").to_bytes(2, "big") + b"printer-make-and-model" + b"\x03")

def parse_ipp_model(data):
    """IPP response (bytes) or ipptool text -> the printer-make-and-model text ('' when absent)."""
    if isinstance(data, str):
        m = re.search(r"printer-make-and-model \([^)]*\) = (.+)", data); return m.group(1).strip() if m else ""
    i = (data or b"").find(b"printer-make-and-model")
    if i < 0: return ""
    j = i + len("printer-make-and-model"); n = int.from_bytes(data[j:j + 2], "big")
    return data[j + 2:j + 2 + n].decode("utf-8", "replace").strip()

def ipp_probe(uri, timeout=3):
    """Ask a local ipp-usb port for the printer's model. '' when nothing answers or it is not a printer."""
    import urllib.request
    try:
        rq = urllib.request.Request(uri.replace("ipp://", "http://"), data=ipp_request(uri), headers={"Content-Type": "application/ipp"})
        with urllib.request.urlopen(rq, timeout=timeout) as r: return parse_ipp_model(r.read())
    except Exception: return ""

def ipp_usb_printers(probe=None):
    """[(uri, model)] for printers that ipp-usb exposes on localhost (ports 60000..60015). Such a printer is used through IPP: the old usb:// backend
    cannot open it because ipp-usb holds the USB interface, which makes every job wait forever."""
    probe = probe or ipp_probe; out = []
    for port in range(60000, 60016):
        uri = "ipp://localhost:%d/ipp/print" % port
        model = probe(uri)
        if model: out.append((uri, model))
        elif port >= 60003 and not out: break                                     # nothing on the first ports: no ipp-usb printer
    return out

def repoint_plan(lpstat_v, ipp_list):
    """Queues that still point at usb:// although the same printer is reachable over IPP -> [(queue, ipp_uri)]."""
    plan = []
    for m in re.finditer(r"^device for ([^:]+):\s*(usb://\S+)", lpstat_v or "", re.M):
        q = m.group(1); qt = tokens(q)
        for uri, model in ipp_list:
            mt = set(tokens(model))
            if qt and sum(1 for t in qt if t in mt) / len(qt) >= 0.75: plan.append((q, uri)); break
    return plan

def lpadmin_ipp(name, uri):
    if run(["lpadmin", "-p", name, "-E", "-v", uri, "-m", "everywhere", "-o", "printer-error-policy=retry-job"], timeout=90).returncode != 0: return False
    if "no system default" in run(["lpstat", "-d"]).stdout: run(["lpadmin", "-d", name])
    return queue_ok(name)

def queue_ok(name):
    """The queue exists, accepts jobs and is enabled. Fixes the common 'disabled/paused' state. True only when it really is usable."""
    run(["cupsenable", name]); run(["cupsaccept", name])
    st = run(["lpstat", "-p", name]).stdout
    return bool(st) and "disabled" not in st

def fix_printing(say=print):
    """Repair printing: restart the services, un-stick the queues, move usb:// queues of IPP printers to IPP, make missing queues. Prints what it did."""
    say("Restarting printing services...")
    for svc in ("ipp-usb.service", "cups.service"): run(["systemctl", "restart", svc], timeout=60)
    time.sleep(3)
    ipp = ipp_usb_printers(); say("Printers found through ipp-usb: %d" % len(ipp))
    for q, uri in repoint_plan(run(["lpstat", "-v"]).stdout, ipp):
        say("Moving %s to the driverless connection" % q); lpadmin_ipp(q, uri)
    for ln in run(["lpstat", "-p"]).stdout.splitlines():
        m = re.match(r"printer (\S+)", ln)
        if m:
            if not queue_ok(m.group(1)): say("Queue %s could not be enabled" % m.group(1))
    run(["cancel", "-a"]); say("Stuck print jobs cleared")
    evs = handle_printer()
    say("New printers set up: %d" % len(evs))
    shown = run(["lpstat", "-p", "-d"]).stdout.strip()
    say(shown or "No printer queue exists. Check the cable and that the printer is switched on.")
    return 0


def handle_printer(base=EVENTS):
    """Make queues for printers that have none yet. Returns the events written."""
    evs = []
    run(["systemctl", "start", "cups.service"], timeout=30); time.sleep(2)          # ipp-usb / cups need a moment after the plug
    lpv = run(["lpinfo", "-v"], timeout=90).stdout; lps = run(["lpstat", "-v"]).stdout
    inst = installed_set()
    ipp = ipp_usb_printers(); done_uris = configured_uris(lps)
    for q, uri in repoint_plan(lps, ipp): lpadmin_ipp(q, uri)                       # an older queue that cannot print
    for uri, model in ipp:
        if uri in done_uris: queue_ok(queue_name("", model)); continue
        name = queue_name("", model); key = "printer:ipp:" + model.lower()
        ok = lpadmin_ipp(name, uri)
        evs.append(write_event({"kind": "printer", "name": model, "key": key, "uri": uri, "queue": name, "packages": [], "ppd": "everywhere", "action": "queue", "status": "ready" if ok else "failed"}, base))
    if ipp: return evs                                                              # driverless printers need nothing else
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
    if run(["lpadmin", "-p", name, "-E", "-v", uri, "-m", ppd, "-o", "printer-error-policy=retry-job"]).returncode != 0: return False
    if "no system default" in run(["lpstat", "-d"]).stdout: run(["lpadmin", "-d", name])
    return queue_ok(name)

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
