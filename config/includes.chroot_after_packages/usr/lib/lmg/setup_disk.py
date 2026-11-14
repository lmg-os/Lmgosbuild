"""LMG OS installer: reading and changing the partition table of a disk (no GUI).

Everything is expressed in bytes; the sector size is read from the disk. Partitions start and end on 1 MiB boundaries.
`layout()` is what the partition pages draw; `apply_plan()` is what the installer does with the person's choices.
"""
import json, os, re, shutil, subprocess, tempfile, time
from setup_engine import run, log, part, InstallError

MIB = 1024 * 1024
FS_MKFS = {"ext4": "mkfs.ext4", "btrfs": "mkfs.btrfs", "xfs": "mkfs.xfs", "fat32": "mkfs.vfat", "swap": "mkswap"}


def fs_available():
    """File systems this image can create (so the page only offers what works)."""
    out = ["ext4"]
    for fs in ("btrfs", "xfs"):
        if shutil.which(FS_MKFS[fs]): out.append(fs)
    out += ["fat32", "swap"]
    return out


def _sector_size(dev):
    try: return int(run(["blockdev", "--getss", dev], check=False).stdout.strip() or 512)
    except Exception: return 512


def _parse_parted(text):
    """parted -m output -> (table, [rows]); a row is {num, start, end(inclusive), size, fs, name, flags, free}"""
    table = ""; rows = []
    for line in text.splitlines():
        line = line.strip().rstrip(";")
        if not line or line == "BYT":
            continue
        f = line.split(":")
        if f[0].startswith("/dev/"):
            table = f[5] if len(f) > 5 else ""; continue
        if len(f) < 5: continue
        def b(x): return int(x.rstrip("B"))
        try:
            free = f[4] == "free"
            rows.append({"num": 0 if free else int(f[0]), "start": b(f[1]), "end": b(f[2]), "size": b(f[3]), "free": free,
                         "fs": "" if free else f[4], "name": "" if free else (f[5] if len(f) > 5 else ""),
                         "flags": [] if free else [x.strip() for x in (f[6] if len(f) > 6 else "").split(",") if x.strip()]})
        except ValueError:
            continue
    return table, rows


def read_table(dev):
    r = run(["parted", "-m", "-s", dev, "unit", "B", "print", "free"], check=False)
    return _parse_parted(r.stdout)


def _blk(dev):
    """lsblk facts by partition device: fstype, label, uuid, parttype name"""
    try: data = json.loads(run(["lsblk", "-J", "-p", "-o", "NAME,FSTYPE,LABEL,UUID,PARTTYPENAME", dev], check=False).stdout)
    except Exception: return {}
    out = {}
    def walk(nodes):
        for n in nodes or []:
            out[n["name"]] = n; walk(n.get("children"))
    walk(data.get("blockdevices"))
    return out


class _Mnt:
    """Mount a partition read-only for a moment (to see what lives on it)."""
    def __init__(self, dev, fs):
        self.dev = dev; self.fs = fs; self.dir = None
    def __enter__(self):
        d = tempfile.mkdtemp(prefix="lmgprobe")
        cmd = ["mount", "-o", "ro,noload" if self.fs in ("ext4", "ext3") else "ro"]
        if self.fs == "ntfs": cmd = ["mount", "-t", "ntfs-3g", "-o", "ro"]
        r = subprocess.run(cmd + [self.dev, d], capture_output=True, text=True, timeout=30)
        if r.returncode != 0:
            os.rmdir(d); return None
        self.dir = d; return d
    def __exit__(self, *a):
        if self.dir:
            subprocess.run(["umount", "-l", self.dir], capture_output=True)
            try: os.rmdir(self.dir)
            except OSError: pass


def probe_os(dev, fs):
    """'Windows', 'Windows Boot Manager', 'LMG OS 1.1', 'Debian GNU/Linux 13', ... or ''"""
    if fs not in ("ntfs", "ext4", "ext3", "btrfs", "xfs", "vfat"): return ""
    try:
        with _Mnt(dev, "ntfs" if fs == "ntfs" else fs) as d:
            if not d: return ""
            if os.path.isdir(d + "/Windows/System32"): return "Windows"
            if os.path.isdir(d + "/EFI/Microsoft"): return "Windows Boot Manager"
            if os.path.exists(d + "/etc/lmg-release"):
                try: return "LMG OS " + open(d + "/etc/lmg-release").read().split()[0]
                except Exception: return "LMG OS"
            for p in (d + "/etc/os-release", d + "/usr/lib/os-release"):
                if os.path.exists(p):
                    m = re.search(r'^PRETTY_NAME="?([^"\n]+)', open(p, errors="replace").read(), re.M)
                    if m: return m.group(1)
            if os.path.isdir(d + "/EFI"): return "EFI"
    except Exception as e:
        log("probe %s: %r" % (dev, e))
    return ""


def fs_usage(dev, fs):
    """(used_bytes, smallest_size_bytes, can_shrink, why_not) for NTFS and ext4; (None, None, False, '') otherwise."""
    try:
        if fs == "ntfs":
            r = run(["ntfsresize", "--info", "-f", "-b", dev], check=False, timeout=60)
            t = r.stdout + r.stderr
            m_min = re.search(r"resize at (\d+) bytes", t); m_cur = re.search(r"Current volume size: (\d+) bytes", t)
            m_used = re.search(r"Space in use\s*:\s*(\d+) MB", t)
            if not m_min: return None, None, False, "windows-not-clean"
            used = int(m_used.group(1)) * MIB if m_used else int(m_min.group(1))
            return used, int(m_min.group(1)), True, ""
        if fs in ("ext4", "ext3", "ext2"):
            r = run(["dumpe2fs", "-h", dev], check=False, timeout=30)
            g = lambda k: int((re.search(r"^%s:\s+(\d+)" % k, r.stdout, re.M) or [0, 0])[1])
            bs, blocks, free = g("Block size"), g("Block count"), g("Free blocks")
            if not bs: return None, None, False, ""
            used = (blocks - free) * bs
            return used, int(used * 1.15) + 256 * MIB, True, ""
    except Exception as e:
        log("usage %s: %r" % (dev, e))
    return None, None, False, ""


def layout(dev, deep=True):
    """The disk as the pages draw it: partitions and free spaces in order."""
    table, rows = read_table(dev)
    blk = _blk(dev)
    ss = _sector_size(dev)
    out = []
    for r in rows:
        if r["free"]:
            # parted lists tiny gaps between partitions: they are not usable
            s = -(-r["start"] // MIB) * MIB; e = ((r["end"] + 1) // MIB) * MIB - 1
            if e - s + 1 >= 8 * MIB: out.append({"kind": "free", "start": s, "end": e, "size": e - s + 1})
            continue
        pdev = part(dev, r["num"]); b = blk.get(pdev, {})
        fs = (b.get("fstype") or r["fs"] or "").lower()
        fs = {"vfat": "fat32", "fat32": "fat32", "ntfs": "ntfs", "linux-swap(v1)": "swap", "swap": "swap", "crypto_luks": "luks"}.get(fs, fs)
        esp = "esp" in r["flags"]; bios = "bios_grub" in r["flags"]
        item = {"kind": "part", "dev": pdev, "num": r["num"], "start": r["start"], "end": r["end"], "size": r["size"], "fs": fs,
                "label": b.get("label") or r["name"] or "", "esp": esp, "bios_grub": bios, "os": "", "used": None, "min": None,
                "can_shrink": False, "why": "", "flags": r["flags"]}
        if deep and not bios and fs in ("ntfs", "ext4", "ext3", "btrfs", "xfs", "fat32"):
            item["os"] = probe_os(pdev, "vfat" if fs == "fat32" else fs)
            if fs in ("ntfs", "ext4"):
                item["used"], item["min"], item["can_shrink"], item["why"] = fs_usage(pdev, fs)
        out.append(item)
    return {"dev": dev, "table": table, "sector": ss, "parts": out}


def other_systems(dev):
    """Systems already on the disk (for the dual-boot menu and for the warnings)."""
    return sorted(set(p["os"] for p in layout(dev)["parts"] if p.get("os") and p["os"] != "EFI"))


# ------------------------------------------------------------------ changing the table
def _wait(path, secs=20):
    end = time.time() + secs
    while time.time() < end:
        run(["udevadm", "settle", "--timeout=5"], check=False)
        if os.path.exists(path): return
        time.sleep(0.4)
    raise InstallError("the partition %s did not appear" % path)


def _nums(dev):
    return set(r["num"] for r in read_table(dev)[1] if not r["free"])


def delete_partition(dev, num):
    run(["wipefs", "-a", "-f", part(dev, num)], check=False)
    run(["parted", "-s", dev, "rm", str(num)])
    run(["partprobe", dev], check=False)


def create_partition(dev, start, end, fs, flag="", label=""):
    """Create a partition [start, end] (bytes, end inclusive) and return its device node."""
    table, _rows = read_table(dev)
    ss = _sector_size(dev)
    s0 = start // ss; s1 = (end + 1) // ss - 1
    before = _nums(dev)
    pfs = {"ext4": "ext4", "btrfs": "btrfs", "xfs": "xfs", "fat32": "fat32", "swap": "linux-swap", "none": "", "": ""}.get(fs, "")
    if table == "gpt":
        cmd = ["parted", "-s", dev, "mkpart", label or "lmg", pfs] if pfs else ["parted", "-s", dev, "mkpart", label or "lmg"]
    else:
        cmd = ["parted", "-s", dev, "mkpart", "primary"] + ([pfs] if pfs else [])
    run(cmd + ["%ds" % s0, "%ds" % s1])
    run(["partprobe", dev], check=False)
    new = sorted(_nums(dev) - before)
    if len(new) != 1: raise InstallError("could not find the new partition on %s" % dev)
    n = new[0]
    if flag: run(["parted", "-s", dev, "set", str(n), flag, "on"])
    run(["partprobe", dev], check=False)
    d = part(dev, n); _wait(d)
    run(["wipefs", "-a", "-f", d], check=False)
    return d


def shrink_partition(dev, num, fs, new_size):
    """Make partition `num` exactly `new_size` bytes (a multiple of 1 MiB) with its file system shrunk first. NTFS and ext4 only."""
    p = part(dev, num)
    rows = {r["num"]: r for r in read_table(dev)[1] if not r["free"]}
    r = rows[num]; ss = _sector_size(dev)
    if new_size >= r["size"]: return
    if fs == "ntfs":
        t = run(["ntfsresize", "-f", "--no-action", "-s", str(new_size), p], check=False, input="y\n", timeout=300)
        if t.returncode != 0:
            raise InstallError("Windows is not completely shut down (fast start-up or hibernation) or its disk needs a check. Start Windows, choose Restart, then try again. (%s)" % (t.stdout + t.stderr).strip()[-200:])
        run(["ntfsresize", "-f", "-s", str(new_size), p], input="y\n", timeout=3600)
    elif fs in ("ext4", "ext3", "ext2"):
        run(["e2fsck", "-f", "-y", p], check=False, timeout=3600)
        run(["resize2fs", p, "%dK" % (new_size // 1024)], timeout=3600)
    else:
        raise InstallError("cannot shrink a %s file system" % fs)
    end_s = (r["start"] + new_size) // ss - 1
    run(["parted", "---pretend-input-tty", dev, "resizepart", str(num), "%ds" % end_s], input="Yes\n")
    run(["partprobe", dev], check=False)
    time.sleep(1)
