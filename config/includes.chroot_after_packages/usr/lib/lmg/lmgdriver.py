"""LMG Driver: finds the drivers, firmware and gaming packages that fit THIS computer, tells how much they weigh, downloads them
and installs them at the update screen after a restart (same safe way as system updates).

Everything that needs no root (detecting the hardware, choosing packages) is plain functions, testable without a computer.
The root parts (search online, download, prepare) are run by lmg-helper: driver-scan / driver-download / driver-apply."""
import json, os, re, shutil, subprocess, time

import lmgupdate as U

VAR = U.VAR
RUN = U.RUN
INFO = VAR + "/driver-info.json"
STATE = RUN + "/driver-state.json"
PKGS = VAR + "/driver-pkgs.json"

PROTECTED_REMOVE = re.compile(r"^(lmg-|xfce|xorg|xserver-xorg$|lightdm|linux-image|systemd$|libc6|dpkg|apt$|grub)")


# ------------------------------------------------------------------ hardware
def parse_lspci(text):
    """lspci -nnk output -> list of devices: {slot, cls, vendor, device, name, driver}."""
    devs, cur = [], None
    for line in (text or "").splitlines():
        if line and not line[0].isspace():
            m = re.match(r"^(\S+)\s+(.+?)\s+\[([0-9a-f]{4})\]:\s+(.*?)\s+\[([0-9a-f]{4}):([0-9a-f]{4})\]", line)
            if m:
                cur = {"slot": m.group(1), "cls": m.group(3), "kind": m.group(2), "vendor": m.group(5), "device": m.group(6),
                       "name": m.group(4), "driver": ""}
                devs.append(cur)
            else:
                cur = None
        elif cur is not None and "Kernel driver in use:" in line:
            cur["driver"] = line.split(":", 1)[1].strip()
    return devs


VENDORS = {"8086": "intel", "1002": "amd", "10de": "nvidia"}


def gpu_info(d, vulkan_ok=None):
    """One graphics card -> {vendor, name, driver, vulkan}. vulkan: can the card run Vulkan (DXVK)? The old AMD cards (radeon driver) cannot."""
    v = VENDORS.get(d["vendor"], "other")
    drv = d.get("driver", "")
    if v == "amd":
        vk = drv == "amdgpu" if drv else not re.search(r"\b(HD ?[2-6]\d{3}|Radeon (HD )?[2-6]\d{3}|Cedar|Redwood|Juniper|Cypress|Palm|Wrestler|Cayman|Barts|Turks|Caicos)\b", d["name"], re.I)
    elif v == "intel":
        vk = True
        # Intel before Ivy Bridge has no Vulkan driver (HD Graphics 2000/3000, GMA, Arrandale, Sandy Bridge)
        if re.search(r"(Sandy Bridge|2nd Generation Core|1st Generation Core|Arrandale|Clarkdale|GMA|Mobile 4 Series|Intel 945|Core Processor Integrated)", d["name"], re.I):
            vk = False
    elif v == "nvidia":
        vk = True
    else:
        vk = False
    if vulkan_ok is not None and v != "amd":
        vk = bool(vulkan_ok) or vk
    return {"vendor": v, "name": d["name"], "driver": drv, "vulkan": bool(vk), "id": d["vendor"] + ":" + d["device"]}


def detect(lspci_text=None, lsusb_text=None, has_battery=None, wine=None, vulkaninfo=None):
    """What the computer has. Every argument can be given (tests) or is read from the machine."""
    def out(cmd):
        try:
            return subprocess.run(cmd, capture_output=True, text=True, timeout=20).stdout
        except Exception:
            return ""
    devs = parse_lspci(lspci_text if lspci_text is not None else out(["lspci", "-nnk"]))
    usb = lsusb_text if lsusb_text is not None else out(["lsusb"])
    vk_out = vulkaninfo if vulkaninfo is not None else (out(["vulkaninfo", "--summary"]) if shutil.which("vulkaninfo") else "")
    vk_real = bool(re.search(r"deviceName\s*=\s*(?!.*llvmpipe)", vk_out)) if vk_out else None
    gpus = [gpu_info(d, vk_real) for d in devs if d["cls"] in ("0300", "0302", "0380")]
    wifi = sorted({d["vendor"] for d in devs if d["cls"] == "0280"})
    audio_intel = any(d["cls"] in ("0403", "0401") and d["vendor"] == "8086" for d in devs)
    printers = bool(re.search(r"printer", usb, re.I))
    hp = bool(re.search(r"ID 03f0:", usb)) and printers
    bat = has_battery if has_battery is not None else bool(os.path.isdir("/sys/class/power_supply") and any(n.startswith("BAT") for n in os.listdir("/sys/class/power_supply")))
    wn = wine if wine is not None else bool(shutil.which("wine") or shutil.which("wine64"))
    try: cpuinfo = open("/proc/cpuinfo").read()
    except Exception: cpuinfo = ""
    cpu = "intel" if "GenuineIntel" in cpuinfo else "amd" if "AuthenticAMD" in cpuinfo else ""
    bt = bool(re.search(r"bluetooth", usb, re.I)) or any(d["cls"] == "0d11" for d in devs)
    fp = bool(re.search(r"ID (138a|06cb|27c6|147e|04f3):.*(fingerprint|finger)", usb, re.I)) or bool(re.search(r"fingerprint", usb, re.I))
    eth = sorted({d["vendor"] for d in devs if d["cls"] == "0200"})
    return {"cpu": cpu, "bluetooth": bt, "fingerprint": fp, "eth": eth, "gpus": gpus, "wifi": wifi, "audio_intel": audio_intel, "printers": printers, "hp": hp, "laptop": bat, "wine": wn}


# ------------------------------------------------------------------ what to offer
WIFI_FW = {"8086": ["firmware-iwlwifi"], "10ec": ["firmware-realtek"], "168c": ["firmware-atheros"], "14e4": ["firmware-brcm80211", "firmware-b43-installer"],
           "1814": ["firmware-misc-nonfree"], "11ab": ["firmware-libertas"]}

GAMING_COMMON = ["gamemode", "libgamemode0:i386", "libgamemodeauto0:i386", "mangohud", "mangohud:i386", "vulkan-tools"]
GAMING_VULKAN = ["mesa-vulkan-drivers", "mesa-vulkan-drivers:i386", "libvulkan1:i386", "libgl1-mesa-dri:i386", "libglx-mesa0:i386",
                 "dxvk", "dxvk-wine64", "dxvk-wine32", "vkd3d"]
GAMING_OLD = ["libgl1-mesa-dri:i386", "libglx-mesa0:i386", "libgl1:i386"]
GAMING_NVIDIA = ["nvidia-driver-libs:i386", "libnvidia-glx:i386"]


def items(hw):
    """Candidate groups for this computer: [{id, cat, en, fa, pkgs}]. cat: gpu | firmware | gaming | printer."""
    out = []
    kinds = {g["vendor"] for g in hw["gpus"]}
    if "nvidia" in kinds:
        out.append({"id": "gpu-nvidia", "cat": "gpu", "en": "NVIDIA graphics driver", "fa": "درایور گرافیک NVIDIA", "pkgs": ["nvidia-driver", "firmware-misc-nonfree"]})
    if "amd" in kinds:
        out.append({"id": "gpu-amd", "cat": "gpu", "en": "AMD graphics driver and firmware", "fa": "درایور و firmware گرافیک AMD", "pkgs": ["firmware-amd-graphics", "mesa-vulkan-drivers", "xserver-xorg-video-amdgpu"] if any(g["vendor"] == "amd" and g["vulkan"] for g in hw["gpus"]) else ["firmware-amd-graphics", "xserver-xorg-video-radeon"]})
    if "intel" in kinds:
        out.append({"id": "gpu-intel", "cat": "gpu", "en": "Intel graphics (video acceleration)", "fa": "گرافیک Intel (شتاب ویدیو)", "pkgs": ["intel-media-va-driver", "i965-va-driver", "mesa-vulkan-drivers"]})
    for v in hw["wifi"]:
        if v in WIFI_FW:
            out.append({"id": "wifi-" + v, "cat": "firmware", "en": "Wi-Fi firmware", "fa": "firmware وای‌فای", "pkgs": WIFI_FW[v]})
    if hw["audio_intel"]:
        out.append({"id": "audio-sof", "cat": "firmware", "en": "Sound firmware (Intel)", "fa": "firmware صدا (Intel)", "pkgs": ["firmware-sof-signed"]})
    if hw["printers"]:
        out.append({"id": "printer", "cat": "printer", "en": "Printer drivers", "fa": "درایور چاپگر", "pkgs": ["cups", "printer-driver-all"] + (["hplip"] if hw["hp"] else [])})
    if hw.get("cpu") == "intel":
        out.append({"id": "microcode", "cat": "firmware", "en": "Processor microcode (Intel) - security and stability fixes", "fa": "میکروکد پردازنده (Intel) - رفع مشکلات امنیتی و پایداری", "pkgs": ["intel-microcode"]})
    if hw.get("cpu") == "amd":
        out.append({"id": "microcode", "cat": "firmware", "en": "Processor microcode (AMD) - security and stability fixes", "fa": "میکروکد پردازنده (AMD) - رفع مشکلات امنیتی و پایداری", "pkgs": ["amd64-microcode"]})
    if hw.get("bluetooth"):
        out.append({"id": "bluetooth", "cat": "firmware", "en": "Bluetooth support and firmware", "fa": "پشتیبانی و firmware بلوتوث", "pkgs": ["bluez", "blueman", "firmware-atheros", "firmware-realtek"]})
    if "10ec" in hw.get("eth", []):
        out.append({"id": "eth-realtek", "cat": "firmware", "en": "Realtek network card firmware", "fa": "firmware کارت شبکه Realtek", "pkgs": ["firmware-realtek"]})
    if "14e4" in hw.get("eth", []):
        out.append({"id": "eth-broadcom", "cat": "firmware", "en": "Broadcom network card firmware", "fa": "firmware کارت شبکه Broadcom", "pkgs": ["firmware-bnx2", "firmware-misc-nonfree"]})
    if hw.get("fingerprint"):
        out.append({"id": "fingerprint", "cat": "firmware", "en": "Fingerprint reader support", "fa": "پشتیبانی اثرانگشت", "pkgs": ["fprintd", "libpam-fprintd"]})
    if hw.get("laptop"):
        out.append({"id": "laptop", "cat": "firmware", "en": "Laptop power and heat control (longer battery, cooler)", "fa": "مدیریت برق و دمای لپ‌تاپ (باتری بیشتر، خنک‌تر)", "pkgs": ["tlp", "tlp-rdw"] + (["thermald"] if hw.get("cpu") == "intel" else [])})
    # gaming: the right tools for the kind of graphics card
    vulkan = any(g["vulkan"] for g in hw["gpus"])
    g = list(GAMING_COMMON)
    g += GAMING_VULKAN if vulkan else GAMING_OLD
    if "nvidia" in kinds:
        g += GAMING_NVIDIA
    if hw["wine"]:
        g.append("wine32:i386")
    out.append({"id": "gaming", "cat": "gaming", "gpu_vulkan": vulkan, "en": "Windows Gaming (Wine for games, graphics libraries, FPS counter)",
                "fa": "Windows Gaming (Wine برای بازی، کتابخانه‌های گرافیکی، نمایش FPS)", "pkgs": g})
    return out


def resolve(its, installed, available):
    """Keep only what is really missing and really exists. installed(pkg) / available(pkg) -> bool."""
    res = []
    for it in its:
        need = [p for p in dict.fromkeys(it["pkgs"]) if available(p) and not installed(p)]
        if need:
            d = dict(it); d["pkgs"] = need; res.append(d)
    return res


# ------------------------------------------------------------------ apt (root)
def _apt(cmd, **kw):
    return subprocess.run(["apt-get"] + U.src_opts() + cmd, capture_output=True, text=True, env=U.env(), **kw)


def installed(pkg):
    r = subprocess.run(["dpkg-query", "-W", "-f", "${db:Status-Abbrev}", pkg], capture_output=True, text=True)
    return r.returncode == 0 and r.stdout.strip().startswith("ii")


def available(pkg):
    r = subprocess.run(["apt-cache", "policy", pkg], capture_output=True, text=True, env=U.env())
    m = re.search(r"Candidate:\s*(\S+)", r.stdout or "")
    return bool(m) and m.group(1) != "(none)"


def sizes(pkgs):
    """Bytes still to download for these packages (what is already in the cache is not counted) and the list apt will really install."""
    if not pkgs:
        return 0, []
    r = _apt(["--print-uris", "-y", "install"] + pkgs)
    total = 0
    for l in r.stdout.splitlines():
        if l.startswith("'"):
            p = l.split()
            if len(p) >= 3 and p[2].isdigit():
                total += int(p[2])
    s = _apt(["-s", "install"] + pkgs)
    inst = [m.group(1) for m in re.finditer(r"^Inst (\S+)", s.stdout, re.M)]
    return total, inst


def set_state(**kw):
    st = U.read_json(STATE, {}) or {}
    st.update(kw); st["ts"] = int(time.time())
    try:
        U.write_json(STATE, st)
    except Exception:
        pass


def scan(server=None):
    """Search online and write INFO. Returns the info dict."""
    if U.is_live():
        return {"live": True}
    U.clean_sources()
    set_state(phase="checking", percent=0, error=None)
    U.clear_once()
    if server and not U.use_server(server):
        info = {"error": "slow", "checked": int(time.time())}
        U.write_json(INFO, info); set_state(phase="idle", error="slow"); return info
    if "i386" not in subprocess.run(["dpkg", "--print-foreign-architectures"], capture_output=True, text=True).stdout:
        subprocess.run(["dpkg", "--add-architecture", "i386"])
    if not U.apt_update():
        info = {"error": U.LAST_ERROR, "checked": int(time.time())}
        U.write_json(INFO, info); set_state(phase="idle", error=U.LAST_ERROR); return info
    hw = detect()
    its = resolve(items(hw), installed, available)
    allp = list(dict.fromkeys(p for it in its for p in it["pkgs"]))
    total, inst = sizes(allp)
    for it in its:
        it["size"], _ = sizes(it["pkgs"])
    info = {"checked": int(time.time()), "items": its, "total": total, "count": len(inst), "downloaded": bool(allp) and total == 0,
            "hw": {"gpus": [g["name"] for g in hw["gpus"]], "vulkan": any(g["vulkan"] for g in hw["gpus"]), "laptop": hw["laptop"]}, "error": None}
    U.write_json(INFO, info)
    set_state(phase="ready" if info["downloaded"] else "idle", percent=100 if info["downloaded"] else 0, error=None)
    return info


def pick(ids=None):
    """The packages of the chosen items (all when ids is empty)."""
    info = U.read_json(INFO, {}) or {}
    its = [it for it in info.get("items", []) if not ids or it["id"] in ids]
    return list(dict.fromkeys(p for it in its for p in it["pkgs"]))


def download(ids=None):
    if U.is_live():
        return 3
    pk = pick(ids)
    if not pk:
        return 6
    U.write_json(PKGS, {"packages": pk, "ts": int(time.time())})
    set_state(phase="downloading", percent=0, error=None)
    cmd = ["apt-get"] + U.src_opts() + U.APT_OPTS + ["-d", "-o", "{FD}", "-o", "Acquire::Retries=3", "install"] + pk

    def cb(line):
        s = U.parse_status_line(line)
        if s and s[0] == "dlstatus":
            set_state(phase="downloading", percent=round(s[1], 1))
    rc = U.run_logged(cmd, cb)
    if rc != 0:
        set_state(phase="error", error="download", message=U.tail_log(25)); return 1
    info = U.read_json(INFO, {}) or {}
    done = set(ids) if ids else {it["id"] for it in info.get("items", [])}
    for it in info.get("items", []):
        if it["id"] in done:
            it["size"] = 0            # in the cache now
    info["downloaded"] = True
    U.write_json(INFO, info)
    set_state(phase="ready", percent=100, error=None)
    return 0


def prepare():
    """Check everything is downloaded, write what will be installed (the update screen verifies it). Returns (rc, message)."""
    if U.is_live():
        return 3, "Drivers can only be installed on an installed system, not in the live session."
    pk = (U.read_json(PKGS, {}) or {}).get("packages", [])
    if not pk:
        return 6, "There is nothing to install."
    total, _ = sizes(pk)
    if total > 0:
        return 7, "The packages are not completely downloaded yet."
    s = _apt(["-s", "install"] + pk)
    plan = []
    for l in s.stdout.splitlines():
        m = re.match(r"^Inst (\S+)(?: \[([^\]]+)\])? \((\S+) ", l)
        if m:
            plan.append({"name": m.group(1), "old": m.group(2), "new": m.group(3)})
        m = re.match(r"^Remv (\S+)", l)
        if m and PROTECTED_REMOVE.match(m.group(1)):
            return 8, "Installing these would remove an important package (" + m.group(1) + "). Nothing was changed."
    if not plan:
        return 6, "There is nothing to install."
    U.write_json(U.PLAN, {"packages": plan, "ts": int(time.time()), "kind": "driver"})
    return 0, "ok"


def install(progress):
    """At the update screen: install the downloaded packages (no network). progress(percent, text)."""
    pk = (U.read_json(PKGS, {}) or {}).get("packages", [])
    cmd = ["apt-get"] + U.src_opts() + U.APT_OPTS + ["--no-download", "-o", "{FD}", "install"] + pk

    def cb(line):
        s = U.parse_status_line(line)
        if s and s[0] == "pmstatus":
            m = re.search(r"(Installing|Unpacking|Preparing|Configuring|Removing|Running)\s+(\S+)", s[2])
            progress(s[1], (m.group(1) + " " + m.group(2)) if m else s[2])
    rc = U.run_logged(cmd, cb)
    if rc != 0:
        U.log("driver install failed, trying to finish interrupted configuration")
        U.run_logged(["dpkg", "--configure", "-a", "--force-confdef", "--force-confold"])
        rc = U.run_logged(["apt-get"] + U.APT_OPTS + ["--no-download", "-f", "install"])
    return rc == 0, ("" if rc == 0 else "The packages could not be installed.")


# ------------------------------------------------------------------ install right now (no restart)
NEEDS_RESTART = re.compile(r"^(nvidia-driver|nvidia-kernel-dkms|firmware-amd-graphics|xserver-xorg-video-)")
RELOAD_SERVICES = ["cups", "bluetooth", "tlp", "thermald", "fprintd"]


def reload_hardware(pk, run=subprocess.run):
    """After the packages are in: make the running system pick them up without a restart.
    Wi-Fi / sound firmware: reload the kernel module that drives the device; services (printing, Bluetooth, power): restart; udev: replay."""
    fw = any(re.match(r"^(firmware-|linux-firmware)", p) for p in pk)
    if fw:
        for d in parse_lspci(subprocess.run(["lspci", "-nnk"], capture_output=True, text=True).stdout):
            if d["cls"] in ("0280", "0403", "0401") and d["driver"]:
                m = d["driver"]
                if re.match(r"^[a-z0-9_]+$", m):
                    U.log("driver reload: " + m)
                    run(["modprobe", "-r", m], capture_output=True, text=True, timeout=60)
                    run(["modprobe", m], capture_output=True, text=True, timeout=60)
    for svc in RELOAD_SERVICES:
        if any(p == svc or p.startswith(svc) for p in pk) or svc in ("cups",) and any(p.startswith(("cups", "printer-driver", "hplip")) for p in pk):
            run(["systemctl", "try-restart", svc + ".service"], capture_output=True, text=True, timeout=60)
    run(["udevadm", "trigger", "--action=add"], capture_output=True, text=True, timeout=60)
    run(["udevadm", "settle", "--timeout=20"], capture_output=True, text=True, timeout=30)
    return any(NEEDS_RESTART.match(p) for p in pk)


def install_now(ids=None):
    """Install the downloaded packages inside the running system (no restart). Progress goes to the state file. Returns 0 on success."""
    if U.is_live():
        return 3
    pk = (U.read_json(PKGS, {}) or {}).get("packages", [])
    if ids:
        pk = pick(ids) or pk
    if not pk:
        set_state(phase="error", error="nothing", message="There is nothing to install."); return 6
    total, _ = sizes(pk)
    if total > 0:
        set_state(phase="error", error="download", message="The packages are not completely downloaded yet."); return 7
    plan = _apt(["-s", "install"] + pk)
    for l in plan.stdout.splitlines():
        m = re.match(r"^Remv (\S+)", l)
        if m and PROTECTED_REMOVE.match(m.group(1)):
            set_state(phase="error", error="protected", message="Installing these would remove an important package (" + m.group(1) + "). Nothing was changed."); return 8
    set_state(phase="installing", percent=0, error=None, message="", reboot_hint=False)

    def progress(pct, text):
        set_state(phase="installing", percent=round(pct, 1), text=text)
    ok, msg = install(progress)
    if not ok:
        set_state(phase="error", error="install", message=msg or U.tail_log(25)); return 1
    set_state(phase="installing", percent=99, text="Activating")
    hint = reload_hardware(pk)
    info = U.read_json(INFO, {}) or {}
    info["items"] = [it for it in info.get("items", []) if any(not installed(p) for p in it.get("pkgs", []))]
    U.write_json(INFO, info)
    set_state(phase="done", percent=100, error=None, reboot_hint=hint)
    return 0
