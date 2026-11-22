"""LMG Game Engine, part 1: what computer is this? (CPU, graphics, memory) -> a score and a tier (ultralow / low / mid / high).
Pure parsing functions over the text of /proc/cpuinfo, lspci and /proc/meminfo, so they can be tested with samples of real machines."""
import os, re, subprocess

def parse_cpu(cpuinfo):
    name = ""; threads = 0; cores = set(); flags = ""
    cur_phys = cur_core = None
    for ln in cpuinfo.splitlines():
        k, _, v = ln.partition(":"); k = k.strip(); v = v.strip()
        if k == "model name" and not name: name = v
        elif k == "processor": threads += 1
        elif k == "physical id": cur_phys = v
        elif k == "core id": cur_core = v; cores.add((cur_phys, cur_core))
        elif k == "flags" and not flags: flags = v
    return {"name": re.sub(r"\s+", " ", name), "threads": threads or 1, "cores": len(cores) or threads or 1, "avx2": " avx2" in " " + flags}

def parse_mem(meminfo):
    m = re.search(r"MemTotal:\s+(\d+)", meminfo)
    return int(m.group(1)) // 1024 if m else 0         # MB

def parse_lspci(text):
    """[(vendor, name, pci_id)] of the display adapters in `lspci -nn` output."""
    out = []
    for ln in text.splitlines():
        if not re.search(r"\[03(00|02|80)\]", ln): continue
        pid = re.findall(r"\[([0-9a-f]{4}:[0-9a-f]{4})\]", ln); pid = pid[-1] if pid else ""
        body = ln.split("]: ", 1)[-1]
        v = "other"
        if "NVIDIA" in body.upper() or pid.startswith("10de"): v = "nvidia"
        elif "AMD" in body or "ATI" in body or pid.startswith("1002"): v = "amd"
        elif "Intel" in body or pid.startswith("8086"): v = "intel"
        elif re.search(r"VMware|Virtio|QEMU|Red Hat|VirtualBox|Microsoft", body): v = "virtual"
        out.append((v, re.sub(r"\s*\[[0-9a-f]{4}:[0-9a-f]{4}\].*$", "", body).strip(), pid))
    return out

def gpu_score(vendor, name):
    """0..100 rough performance class of a graphics chip by its marketing name (unknown -> a middle-low guess)."""
    n = name.upper()
    if vendor == "virtual": return 10
    if vendor == "intel":
        if re.search(r"UHD GRAPHICS 6[0-1]\d\b|GEMINILAKE|GEMINI LAKE|APOLLO ?LAKE|BAY ?TRAIL|CHERRYVIEW|BRASWELL|HD GRAPHICS (2|3)\d{3}\b|SANDYBRIDGE|IVYBRIDGE", n): return 10
        if re.search(r"HD GRAPHICS (4|5)\d{2,3}\b|HASWELL|BROADWELL|SKYLAKE|KABY|COFFEE|COMET|UHD GRAPHICS 6[2-9]\d|AMBER|WHISKEY", n): return 22
        if re.search(r"ARC|ALCHEMIST|BATTLEMAGE", n): return 62
        if re.search(r"IRIS XE|TIGER ?LAKE|ALDER|RAPTOR|ELKHART|JASPER|ICE ?LAKE|METEOR|LUNAR|ARROW", n): return 38
        return 20
    if vendor == "amd":
        m = re.search(r"RX\s*(\d{3,4})", n)
        if m:
            v = int(m.group(1)); return 45 if v < 600 else 62 if v < 6000 else 78 if v < 7000 else 85
        if re.search(r"VEGA\s*(3|6|8|10|11)\b|RADEON (R[2-7]|HD)|STONEY|CARRIZO|KAVERI|WRESTLER|RADEON GRAPHICS", n): return 24
        if re.search(r"NAVI|RDNA|BARCELO|REMBRANDT|PHOENIX|HAWK|STRIX|780M|680M|890M", n): return 42
        return 28
    if vendor == "nvidia":
        m = re.search(r"(GTX|RTX|GT|GTS)\s*(\d{3,4})", n)
        if m:
            fam, v = m.group(1), int(m.group(2))
            if fam in ("GT", "GTS"): return 18 if v < 700 else 28
            if fam == "GTX": return 45 if v < 1000 else 62 if v < 1650 else 66
            return 74 if v < 3000 else 84 if v < 4000 else 92
        if re.search(r"GEFORCE (8|9)\d{3}|GT ?2\d\d", n): return 22
        return 40
    return 20

def cpu_score(cpu):
    n = cpu["name"].upper(); t, c = cpu["threads"], cpu["cores"]
    if re.search(r"CELERON|PENTIUM (SILVER|GOLD|N|J)|ATOM|ATHLON (SILVER|GOLD)|\bN[2-6]\d{3}\b|\bJ[1-6]\d{3}\b", n) and c <= 4: return 12 if c <= 2 else 20
    if re.search(r"CORE 2|CORE\(TM\)2|PENTIUM 4|ATHLON 64|PHENOM", n): return 15
    s = 14 + min(c, 12) * 5 + (8 if cpu.get("avx2") else 0) + (4 if t > c else 0)
    return min(100, s)

def ram_score(mb):
    return 8 if mb < 3000 else 14 if mb < 5000 else 28 if mb < 9000 else 50 if mb < 17000 else 70

TIERS = ("ultralow", "low", "mid", "high")

def tier_of(gpu, cpu, ram_mb):
    """The weakest part decides, but a very strong graphics card is held back a little by a weak CPU and the other way round."""
    s = min(gpu, cpu * 1.6, ram_score(ram_mb) * 2.2 + 10)
    s = (s * 3 + gpu) / 4 if gpu > s else s
    return "ultralow" if s <= 20 else "low" if s <= 38 else "mid" if s <= 66 else "high"

def classify(cpuinfo, lspci, meminfo):
    cpu = parse_cpu(cpuinfo); ram = parse_mem(meminfo); gpus = parse_lspci(lspci)
    real = [g for g in gpus if g[0] != "virtual"] or gpus
    scored = sorted(((gpu_score(v, n), v, n) for v, n, _ in real), reverse=True)
    best = scored[0] if scored else (20, "other", "unknown")
    t = tier_of(best[0], cpu_score(cpu), ram)
    return {"tier": t, "cpu": cpu, "ram_mb": ram, "gpu": {"score": best[0], "vendor": best[1], "name": best[2]}, "gpus": gpus, "hybrid": len(real) > 1}

def run(cmd):
    try: return subprocess.run(cmd, capture_output=True, text=True, timeout=15).stdout
    except Exception: return ""

def detect():
    def rd(p):
        try: return open(p).read()
        except OSError: return ""
    return classify(rd("/proc/cpuinfo"), run(["lspci", "-nn"]), rd("/proc/meminfo"))

def screen_size():
    """(width, height) of the primary screen from xrandr, or None."""
    m = re.search(r"(\d+)x(\d+)\+\d+\+\d+", " ".join(l for l in run(["xrandr", "--current"]).splitlines() if " connected primary" in l) or run(["xrandr", "--current"]))
    return (int(m.group(1)), int(m.group(2))) if m else None
