"""LMG OS installer engine (no GUI in here: the pages talk to it through setup_server, the tests and the VM test call it directly).

What it does, in order: partition the chosen disk (it is ERASED), optionally encrypt the system partition (LUKS2), make the
file systems, copy the system from the running live image, configure it (name, time zone, language, keyboard, the account),
build the boot files and install GRUB (UEFI or BIOS). Nothing is downloaded at any point.

Modes (cfg["mode"]):
  erase     the whole disk is erased: GPT, [EFI 512 MiB | bios_grub 1 MiB] [/boot 1 GiB, only with encryption] [/ ext4 or LUKS2]
  alongside an NTFS or ext4 partition is shrunk and LMG OS goes into the freed space (the other system stays, GRUB offers both)
  free      LMG OS goes into a chosen free space of the disk
  manual    the person's own plan: delete / create partitions, a mount point (and format or not) for each
  upgrade   (setup_upgrade.py) an installed LMG OS is brought up to this version, files and accounts stay
"""
import json, os, re, shutil, subprocess, time

SRC_CANDIDATES = ("/run/live/rootfs/filesystem.squashfs", "/lib/live/mount/rootfs/filesystem.squashfs")
MEDIUM_CANDIDATES = ("/run/live/medium", "/lib/live/mount/medium")
TARGET = os.environ.get("LMG_SETUP_TARGET", "/run/lmg/target")
LOG = os.environ.get("LMG_SETUP_LOG", "/var/log/lmg-setup.log")
DEFAULT_GROUPS = ["cdrom", "floppy", "sudo", "audio", "dip", "video", "plugdev", "netdev", "lpadmin", "scanner", "bluetooth"]
LOCALES = {"en": "en_US", "fa": "fa_IR", "ar": "ar_EG", "tr": "tr_TR", "ru": "ru_RU", "de": "de_DE", "fr": "fr_FR", "es": "es_ES",
           "it": "it_IT", "pt": "pt_BR", "zh": "zh_CN", "ja": "ja_JP", "ko": "ko_KR", "hi": "hi_IN", "ur": "ur_PK"}
LAYOUTS = {"fa": "us,ir", "ar": "us,ara", "ru": "us,ru", "uk": "us,ua", "he": "us,il", "ur": "us,pk", "hi": "us,in", "el": "us,gr"}
_USER_RE = re.compile(r"^[a-z_][a-z0-9_-]{0,30}$")
_HOST_RE = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?$")


class InstallError(Exception):
    pass


def log(msg):
    try:
        os.makedirs(os.path.dirname(LOG), exist_ok=True)
        with open(LOG, "a", encoding="utf-8", errors="replace") as f:
            f.write(time.strftime("%H:%M:%S ") + str(msg).rstrip("\n") + "\n")
    except Exception:
        pass


def run(cmd, input=None, check=True, timeout=None, env=None):
    """Run a command (no shell), log it, return CompletedProcess. A failure raises InstallError with the tail of its output."""
    log("$ " + " ".join(cmd))
    e = dict(os.environ, LC_ALL="C", DEBIAN_FRONTEND="noninteractive")
    if env: e.update(env)
    r = subprocess.run(cmd, input=input, capture_output=True, text=True, timeout=timeout, env=e)
    out = (r.stdout or "") + (r.stderr or "")
    if out.strip(): log(out.strip()[-3000:])
    if check and r.returncode != 0:
        raise InstallError("%s failed (%d): %s" % (cmd[0], r.returncode, out.strip()[-600:]))
    return r


def chroot(cmd, input=None, check=True, timeout=None):
    return run(["chroot", TARGET] + cmd, input=input, check=check, timeout=timeout)


# ------------------------------------------------------------------ the machine
def is_uefi():
    return os.path.isdir("/sys/firmware/efi")


def part(dev, n):
    """/dev/sda + 1 -> /dev/sda1, /dev/nvme0n1 + 1 -> /dev/nvme0n1p1"""
    return "%s%s%d" % (dev, "p" if re.search(r"\d$", dev) else "", n)


def medium_mount():
    for m in MEDIUM_CANDIDATES:
        if os.path.ismount(m):
            return m
    return None


def parent_disk(dev):
    try:
        r = subprocess.run(["lsblk", "-no", "PKNAME", dev], capture_output=True, text=True)
        p = r.stdout.strip().splitlines()[0].strip() if r.stdout.strip() else ""
        return "/dev/" + p if p else dev
    except Exception:
        return dev


def live_disk():
    """The disk the live system was started from (it must never be offered as a target)."""
    m = medium_mount()
    if not m:
        return None
    try:
        for line in open("/proc/mounts"):
            f = line.split()
            if f[1] == m and f[0].startswith("/dev/"):
                return parent_disk(f[0])
    except OSError:
        pass
    return None


def list_disks():
    """Disks the person may install to, with what is on them now (so nobody erases the wrong one by accident)."""
    try:
        data = json.loads(run(["lsblk", "-J", "-b", "-p", "-o", "NAME,SIZE,MODEL,TYPE,RM,FSTYPE,LABEL,PARTTYPENAME,TRAN,ROTA"]).stdout)
    except Exception as e:
        log("lsblk failed: %r" % (e,)); return []
    skip = live_disk()
    out = []
    for d in data.get("blockdevices", []):
        if d.get("type") != "disk" or d["name"].startswith(("/dev/loop", "/dev/zram", "/dev/ram", "/dev/sr")):
            continue
        if skip and d["name"] == skip:
            continue
        size = int(d.get("size") or 0)
        if size < 8 * 1024 ** 3:
            continue
        found = []
        for c in d.get("children") or []:
            lab = (c.get("label") or "").strip(); fs = (c.get("fstype") or "").strip(); pt = (c.get("parttypename") or "").strip()
            if fs in ("ntfs", "BitLocker") or "Microsoft" in pt: found.append("Windows")
            elif fs == "crypto_LUKS": found.append("encrypted")
            elif fs in ("ext4", "btrfs", "xfs", "f2fs", "ext3"): found.append("Linux" + (" (%s)" % lab if lab else ""))
            elif fs == "vfat" and "EFI" in pt: pass
            elif fs == "apfs" or "Apple" in pt: found.append("macOS")
        out.append({"dev": d["name"], "size": size, "model": (d.get("model") or "").strip() or "Disk",
                    "removable": str(d.get("rm")) in ("1", "True", "true"), "tran": d.get("tran") or "",
                    "ssd": str(d.get("rota")) in ("0", "False", "false"), "found": sorted(set(found)), "parts": len(d.get("children") or [])})
    return out


def timezones():
    zi = "/usr/share/zoneinfo"
    out = []
    try:
        for line in open(os.path.join(zi, "tzdata.zi")):
            if line.startswith("Z "):
                out.append(line.split()[1])
    except OSError:
        pass
    if not out:
        for root, _d, files in os.walk(zi):
            for f in files:
                p = os.path.relpath(os.path.join(root, f), zi)
                if "/" in p and not p.startswith(("posix", "right", "Etc")):
                    out.append(p)
    return sorted(set(z for z in out if "/" in z and not z.startswith(("Etc/", "posix", "right", "SystemV"))))


# ------------------------------------------------------------------ checks
MOUNTS_OK = ("/", "/boot", "/boot/efi", "/home", "swap")
ROOT_MIN = 8 * 1024 ** 3
_RESERVED = ("root", "daemon", "bin", "sys", "sync", "games", "man", "lp", "mail", "news", "uucp", "proxy", "www-data", "backup", "list", "irc", "nobody")


def validate(cfg):
    """Return a list of (field, problem). Empty = fine. The page shows them; the engine refuses to start with any."""
    import setup_disk as D
    err = []
    mode = cfg.get("mode", "erase")
    if mode not in ("erase", "alongside", "free", "manual", "upgrade"):
        return [("mode", "unknown way of installing")]
    if mode == "upgrade":
        return [] if cfg.get("dev") else [("dev", "choose the system to upgrade")]
    test = os.environ.get("LMG_SETUP_TEST") == "1" and cfg.get("_skip_disk_check")      # only the tests on loop devices
    disks = {d["dev"]: d for d in list_disks()} if not test else {}
    if not test and cfg.get("disk") not in disks:
        err.append(("disk", "choose a disk"))
    if not _USER_RE.match(cfg.get("username", "")):
        err.append(("username", "lowercase letters, digits, - and _ only; start with a letter"))
    if cfg.get("username") in _RESERVED:
        err.append(("username", "this name is reserved"))
    if not _HOST_RE.match(cfg.get("hostname", "")):
        err.append(("hostname", "letters, digits and - only"))
    if not cfg.get("password"):
        err.append(("password", "choose a password"))
    if cfg.get("encrypt") and len(cfg.get("luks_pass", "")) < 1:
        err.append(("luks_pass", "choose a passphrase for the encrypted disk"))
    tz = cfg.get("timezone", "")
    if tz and not os.path.exists(os.path.join("/usr/share/zoneinfo", tz)):
        err.append(("timezone", "unknown time zone"))
    if err or test and mode == "erase":
        return err
    disk = cfg.get("disk")
    lay = D.layout(disk, deep=False); parts = {p["dev"]: p for p in lay["parts"] if p["kind"] == "part"}
    free = [p for p in lay["parts"] if p["kind"] == "free"]
    uefi = is_uefi() if cfg.get("uefi") is None else bool(cfg["uefi"])
    if mode == "alongside":
        p = parts.get(cfg.get("shrink_dev"))
        give = int(cfg.get("lmg_size") or 0)
        if not p: err.append(("shrink_dev", "choose the partition to make smaller"))
        elif p["fs"] not in ("ntfs", "ext4"): err.append(("shrink_dev", "only NTFS (Windows) and ext4 partitions can be made smaller"))
        elif give < ROOT_MIN + 2 * 1024 ** 3: err.append(("lmg_size", "LMG OS needs at least 10 GB"))
        else:
            used, mn, can, why = D.fs_usage(p["dev"], p["fs"])
            if not can: err.append(("shrink_dev", "this partition cannot be made smaller right now: start Windows, choose Restart (not Shut down) and try again"))
            elif p["size"] - give < mn: err.append(("lmg_size", "the other system needs more room than this leaves it"))
    elif mode == "free":
        s, e = int(cfg.get("free_start") or -1), int(cfg.get("free_end") or -1)
        if not any(f["start"] <= s and e <= f["end"] for f in free) or e - s + 1 < ROOT_MIN + 2 * 1024 ** 3:
            err.append(("free_start", "this free space is not big enough (10 GB are needed)"))
    elif mode == "manual":
        err += _validate_manual(cfg, lay, uefi)
    if mode in ("alongside", "free") and cfg.get("encrypt") and not cfg.get("luks_pass"):
        err.append(("luks_pass", "choose a passphrase"))
    return err


def _validate_manual(cfg, lay, uefi):
    err = []; plan = cfg.get("plan") or {}
    disk = cfg.get("disk")
    existing = {p["dev"]: p for p in lay["parts"] if p["kind"] == "part"}
    delete = set(plan.get("delete") or [])
    for d in delete:
        if d not in existing: err.append(("plan", "%s is not on this disk" % d))
    items = []
    for u in plan.get("use") or []:
        p = existing.get(u.get("dev"))
        if not p or u["dev"] in delete: err.append(("plan", "%s cannot be used" % u.get("dev"))); continue
        items.append({"mount": u.get("mount") or "", "fs": u.get("fs") or p["fs"], "format": bool(u.get("format")), "size": p["size"], "esp": p["esp"], "bios": p["bios_grub"], "new": False})
    for c in plan.get("create") or []:
        items.append({"mount": c.get("mount") or "", "fs": c.get("fs") or "ext4", "format": True, "size": int(c["end"]) - int(c["start"]) + 1,
                      "esp": c.get("flag") == "esp", "bios": c.get("flag") == "bios_grub", "new": True})
    seen = set()
    for it in items:
        m = it["mount"]
        if m and m not in MOUNTS_OK: err.append(("plan", "unsupported mount point %s" % m))
        if m and m != "swap" and m in seen: err.append(("plan", "%s is used twice" % m))
        seen.add(m)
    root = [i for i in items if i["mount"] == "/"]
    if len(root) != 1: err.append(("plan", "choose exactly one partition for the system (/)"))
    else:
        r = root[0]
        if r["size"] < ROOT_MIN: err.append(("plan", "the system partition must be at least 8 GB"))
        if r["fs"] not in ("ext4", "btrfs", "xfs"): err.append(("plan", "the system partition must be ext4, btrfs or xfs"))
        if not r["format"]: err.append(("plan", "the system partition must be formatted"))
        if cfg.get("encrypt") and not r["new"] and not r["format"]: err.append(("plan", "encryption needs a freshly formatted system partition"))
    if uefi:
        esp = [i for i in items if i["mount"] == "/boot/efi"]
        if len(esp) != 1 or esp[0]["fs"] not in ("fat32", "vfat") or esp[0]["size"] < 90 * 1024 ** 2:
            err.append(("plan", "this computer starts in UEFI mode: choose one FAT32 partition (at least 100 MB) for /boot/efi"))
    elif lay["table"] == "gpt" and not any(i["bios"] for i in items) and not any(p["bios_grub"] for p in existing.values() if p["dev"] not in delete):
        err.append(("plan", "this computer starts in BIOS mode with a GPT disk: add a 1 MB 'BIOS boot' partition"))
    if cfg.get("encrypt"):
        b = [i for i in items if i["mount"] == "/boot"]
        if len(b) != 1 or b[0]["fs"] != "ext4": err.append(("plan", "with encryption, choose a separate ext4 partition for /boot"))
    return err


# ------------------------------------------------------------------ the install
class Installer:
    def __init__(self, cfg, progress=None):
        self.cfg = cfg; self.progress = progress or (lambda pct, key, text: None)
        self.mode = cfg.get("mode", "erase")
        self.mounted = []          # in mount order
        self.luks_open = False
        self.src = None; self.src_mounted = None
        self.items = []            # [{dev, fsdev, mount, fs, format, label, esp}]
        self.root_item = None
        self.uefi = is_uefi() if cfg.get("uefi") is None else bool(cfg["uefi"])
        self.other_os = False

    def step(self, pct, key, text=""):
        log("== [%d%%] %s %s" % (pct, key, text)); self.progress(pct, key, text)

    # ---------------- disk
    def wait_node(self, path, secs=20):
        end = time.time() + secs
        while time.time() < end:
            run(["udevadm", "settle", "--timeout=5"], check=False)
            if os.path.exists(path):
                return
            time.sleep(0.4)
        raise InstallError("the partition %s did not appear" % path)

    def free_disk(self, dev):
        """Nothing of the target disk may be in use: stop swap, unmount, close mappings."""
        try:
            for line in open("/proc/swaps").read().splitlines()[1:]:
                if line.split()[0].startswith(dev): run(["swapoff", line.split()[0]], check=False)
        except OSError:
            pass
        for line in reversed(open("/proc/mounts").read().splitlines()):
            f = line.split()
            if f[0].startswith(dev):
                run(["umount", "-l", f[1]], check=False)
        out = run(["lsblk", "-ln", "-o", "NAME,TYPE", dev], check=False).stdout
        for l in out.splitlines():
            n, _, t = l.partition(" ")
            if t.strip() == "crypt": run(["cryptsetup", "close", n.strip()], check=False)

    def add(self, dev, mount, fs, fmt, label="", esp=False):
        it = {"dev": dev, "fsdev": dev, "mount": mount, "fs": fs, "format": fmt, "label": label, "esp": esp}
        self.items.append(it)
        if mount == "/": self.root_item = it
        return it

    def prepare(self):
        import setup_disk as D
        dev = self.cfg["disk"]; self.disk_layout = None
        self.free_disk(dev)
        if self.mode == "erase": self.prep_erase()
        elif self.mode in ("alongside", "free"): self.prep_region(D)
        elif self.mode == "manual": self.prep_manual(D)
        else: raise InstallError("unknown mode " + self.mode)
        self.other_os = self.mode != "erase"

    def prep_erase(self):
        dev = self.cfg["disk"]; enc = bool(self.cfg.get("encrypt"))
        run(["wipefs", "-a", "-f", dev], check=False)
        run(["sgdisk", "--zap-all", dev], check=False)
        args = ["sgdisk", "-a", "2048", "-o"]
        n = 0; p_esp = p_boot = None
        if self.uefi:
            n += 1; p_esp = part(dev, n); args += ["-n", "%d:0:+512M" % n, "-t", "%d:ef00" % n, "-c", "%d:EFI" % n]
        else:
            n += 1; args += ["-n", "%d:0:+1M" % n, "-t", "%d:ef02" % n, "-c", "%d:BIOS" % n]
        if enc:
            n += 1; p_boot = part(dev, n); args += ["-n", "%d:0:+1G" % n, "-t", "%d:8300" % n, "-c", "%d:boot" % n]
        n += 1; p_root = part(dev, n); args += ["-n", "%d:0:0" % n, "-t", "%d:%s" % (n, "8309" if enc else "8304"), "-c", "%d:root" % n]
        run(args + [dev])
        run(["partprobe", dev], check=False)
        for p in (p_esp, p_boot, p_root):
            if p: self.wait_node(p)
        for p in (p_esp, p_boot, p_root):
            if p: run(["wipefs", "-a", "-f", p], check=False)
        if p_esp: self.add(p_esp, "/boot/efi", "fat32", True, "LMG-EFI", True)
        if p_boot: self.add(p_boot, "/boot", "ext4", True, "lmg-boot")
        self.add(p_root, "/", "ext4", True, "lmg-root")

    def prep_region(self, D):
        """Alongside another system (shrinking a partition) or inside a chosen free space."""
        cfg = self.cfg; dev = cfg["disk"]; enc = bool(cfg.get("encrypt"))
        lay = D.layout(dev, deep=False)
        if self.mode == "alongside":
            p = [x for x in lay["parts"] if x["kind"] == "part" and x["dev"] == cfg["shrink_dev"]][0]
            give = int(cfg["lmg_size"]) // D.MIB * D.MIB
            self.step(2, "partition", "shrinking " + p["dev"])
            D.shrink_partition(dev, p["num"], p["fs"], (p["size"] - give) // D.MIB * D.MIB)
            lay = D.layout(dev, deep=False)
            after = [x for x in lay["parts"] if x["kind"] == "part" and x["dev"] == p["dev"]][0]
            fr = [x for x in lay["parts"] if x["kind"] == "free" and x["start"] >= after["end"] and x["start"] - after["end"] <= 4 * D.MIB]
            if not fr: raise InstallError("the free space after shrinking was not found")
            start, end = fr[0]["start"], fr[0]["end"]
        else:
            start, end = int(cfg["free_start"]), int(cfg["free_end"])
            if cfg.get("lmg_size"): end = min(end, start + int(cfg["lmg_size"]) // D.MIB * D.MIB - 1)
        start = -(-start // D.MIB) * D.MIB; end = ((end + 1) // D.MIB) * D.MIB - 1
        existing_esp = None
        for x in lay["parts"]:
            if x["kind"] == "part" and x["esp"]: existing_esp = x
        if self.uefi and not existing_esp:                 # an ESP might be there without the flag (found by its file system and files)
            for x in lay["parts"]:
                if x["kind"] == "part" and x["fs"] == "fat32" and 90 * D.MIB <= x["size"] <= 2 * 1024 ** 3: existing_esp = x; break
        plan = []                                          # (size or None, fs, mount, flag, label)
        if not self.uefi and lay["table"] == "gpt" and not any(x.get("bios_grub") for x in lay["parts"] if x["kind"] == "part"):
            plan.append((D.MIB, "none", "", "bios_grub", "BIOS"))
        if self.uefi and not existing_esp: plan.append((512 * D.MIB, "fat32", "/boot/efi", "esp", "EFI"))
        if enc: plan.append((1024 * D.MIB, "ext4", "/boot", "", "boot"))
        plan.append((None, "ext4", "/", "", "root"))
        cur = start; made = []
        for size, fs, mount, flag, label in plan:
            e = end if size is None else cur + size - 1
            if e > end or e - cur + 1 < D.MIB: raise InstallError("the space is too small")
            self.step(4, "partition", label)
            made.append((D.create_partition(dev, cur, e, fs, flag, label), fs, mount, label, flag))
            cur = e + 1
        if existing_esp:
            self.add(existing_esp["dev"], "/boot/efi", "fat32", False, "", True)
        for d, fs, mount, label, flag in made:
            if mount: self.add(d, mount, fs, True, "lmg-" + label if label != "EFI" else "LMG-EFI", flag == "esp")

    def prep_manual(self, D):
        cfg = self.cfg; dev = cfg["disk"]; plan = cfg.get("plan") or {}
        lay = D.layout(dev, deep=False)
        nums = {p["dev"]: p["num"] for p in lay["parts"] if p["kind"] == "part"}
        for d in sorted(plan.get("delete") or [], key=lambda x: -nums[x]):
            self.step(3, "partition", "removing " + d); D.delete_partition(dev, nums[d])
        for u in plan.get("use") or []:
            if u.get("mount"):
                pr = [p for p in lay["parts"] if p["kind"] == "part" and p["dev"] == u["dev"]][0]
                self.add(u["dev"], u["mount"], u.get("fs") or pr["fs"], bool(u.get("format")), "lmg-root" if u["mount"] == "/" else "", pr["esp"])
        for c in sorted(plan.get("create") or [], key=lambda x: int(x["start"])):
            self.step(4, "partition", c.get("label") or "")
            d = D.create_partition(dev, int(c["start"]), int(c["end"]), c.get("fs") or "ext4", c.get("flag") or "", c.get("label") or "lmg")
            if c.get("mount"): self.add(d, c["mount"], c.get("fs") or "ext4", True, c.get("label") or "", c.get("flag") == "esp")
        if not self.root_item: raise InstallError("no system partition was chosen")

    def make_fs(self):
        cfg = self.cfg
        for it in self.items:
            if not it["format"] or it["mount"] == "/": continue
            self.mkfs(it)
        r = self.root_item
        if cfg.get("encrypt"):
            run(["cryptsetup", "luksFormat", "--type", "luks2", "--batch-mode", "--key-file=-", r["dev"]], input=cfg["luks_pass"])
            run(["cryptsetup", "open", "--key-file=-", r["dev"], "lmgroot"], input=cfg["luks_pass"])
            self.luks_open = True; r["fsdev"] = "/dev/mapper/lmgroot"
        if r["format"]: self.mkfs(r)

    def mkfs(self, it):
        fs, d, lab = it["fs"], it["fsdev"], it["label"][:16]
        run(["wipefs", "-a", "-f", d], check=False)
        if fs in ("fat32", "vfat"): run(["mkfs.vfat", "-F", "32"] + (["-n", lab[:11]] if lab else []) + [d])
        elif fs == "swap": run(["mkswap"] + (["-L", lab] if lab else []) + [d])
        elif fs == "btrfs": run(["mkfs.btrfs", "-f"] + (["-L", lab] if lab else []) + [d])
        elif fs == "xfs": run(["mkfs.xfs", "-f"] + (["-L", lab] if lab else []) + [d])
        else: run(["mkfs.ext4", "-F", "-q"] + (["-L", lab] if lab else []) + [d])

    def mount_all(self):
        os.makedirs(TARGET, exist_ok=True)
        run(["mount", self.root_item["fsdev"], TARGET]); self.mounted.append(TARGET)
        for it in sorted([i for i in self.items if i["mount"] not in ("/", "swap", "")], key=lambda i: len(i["mount"])):
            mp = TARGET + it["mount"]; os.makedirs(mp, exist_ok=True)
            run(["mount", it["fsdev"], mp]); self.mounted.append(mp)

    # ---------------- copy
    def find_source(self):
        env = os.environ.get("LMG_SETUP_SRC")
        if env:
            return env
        for c in SRC_CANDIDATES:
            if os.path.isdir(c) and os.path.exists(os.path.join(c, "etc")):
                return c
        m = medium_mount()
        if m and os.path.exists(m + "/live/filesystem.squashfs"):
            os.makedirs("/run/lmg/src", exist_ok=True)
            run(["mount", "-t", "squashfs", "-o", "loop,ro", m + "/live/filesystem.squashfs", "/run/lmg/src"])
            self.src_mounted = "/run/lmg/src"
            return "/run/lmg/src"
        raise InstallError("the system image of this USB drive was not found")

    def copy_system(self, lo, hi):
        src = self.find_source().rstrip("/") + "/"
        log("copy from " + src)
        p = subprocess.Popen(["rsync", "-aHAXx", "--numeric-ids", "--info=progress2", "--no-inc-recursive", src, TARGET + "/"],
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
        last = -1; tail = []
        for chunk in iter(lambda: p.stdout.readline(), ""):
            tail = (tail + [chunk.strip()])[-8:]
            for m in re.finditer(r"(\d+)%", chunk):
                v = int(m.group(1))
                if v != last:
                    last = v; self.step(lo + (hi - lo) * v // 100, "copy", "%d%%" % v)
        rc = p.wait()
        if rc not in (0, 23, 24):       # 23/24: some attributes could not be copied (harmless inside a live image)
            raise InstallError("copying the system failed (%d): %s" % (rc, " | ".join(tail)))
        for d in ("proc", "sys", "dev", "run", "tmp", "mnt", "media"):
            os.makedirs(os.path.join(TARGET, d), exist_ok=True)
        os.chmod(TARGET + "/tmp", 0o1777)

    # ---------------- configure
    def binds(self, on):
        pairs = [("/dev", "dev"), ("/dev/pts", "dev/pts"), ("/proc", "proc"), ("/sys", "sys"), ("/run", "run")]
        if on:
            for s, d in pairs:
                run(["mount", "--bind", s, os.path.join(TARGET, d)], check=False)
            if self.uefi:
                os.makedirs(TARGET + "/sys/firmware/efi/efivars", exist_ok=True)
                run(["mount", "-t", "efivarfs", "efivarfs", TARGET + "/sys/firmware/efi/efivars"], check=False)
        else:
            for _s, d in reversed(pairs + [("", "sys/firmware/efi/efivars")]):
                run(["umount", "-l", os.path.join(TARGET, d)], check=False)

    def write(self, path, text, mode=0o644):
        full = TARGET + path
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f: f.write(text)
        os.chmod(full, mode)

    def uuid(self, dev):
        return run(["blkid", "-s", "UUID", "-o", "value", dev]).stdout.strip()

    def fstab(self):
        lines = ["# /etc/fstab: written by the LMG OS installer"]
        opts = {"ext4": "defaults,noatime", "btrfs": "defaults,noatime,compress=zstd:1", "xfs": "defaults,noatime", "fat32": "umask=0077", "vfat": "umask=0077"}
        for it in sorted(self.items, key=lambda i: (i["mount"] != "/", len(i["mount"]))):
            if not it["mount"]: continue
            u = self.uuid(it["fsdev"])
            if it["mount"] == "swap": lines.append("UUID=%s none swap sw 0 0" % u); continue
            fs = {"fat32": "vfat"}.get(it["fs"], it["fs"])
            pas = "1" if it["mount"] == "/" and fs == "ext4" else ("0" if fs in ("btrfs", "xfs") else "2")
            if it["mount"] == "/boot/efi": pas = "1"
            lines.append("UUID=%s %s %s %s 0 %s" % (u, it["mount"], fs, opts.get(it["fs"], "defaults"), pas))
        self.write("/etc/fstab", "\n".join(lines) + "\n")
        if self.cfg.get("encrypt"):
            self.write("/etc/crypttab", "lmgroot UUID=%s none luks,discard\n" % self.uuid(self.root_item["dev"]))

    def configure(self):
        cfg = self.cfg; host = cfg["hostname"]; user = cfg["username"]
        self.fstab()
        # name
        self.write("/etc/hostname", host + "\n")
        self.write("/etc/hosts", "127.0.0.1\tlocalhost\n127.0.1.1\t%s\n::1\tlocalhost ip6-localhost ip6-loopback\nff02::1\tip6-allnodes\nff02::2\tip6-allrouters\n" % host)
        # time zone
        tz = cfg.get("timezone") or "UTC"
        try:
            if os.path.lexists(TARGET + "/etc/localtime"): os.remove(TARGET + "/etc/localtime")
            os.symlink("/usr/share/zoneinfo/" + tz, TARGET + "/etc/localtime")
        except OSError as e:
            log("time zone link failed: %r" % (e,))
        self.write("/etc/timezone", tz + "\n")
        # language and keyboard
        lang = cfg.get("lang", "en"); loc = (cfg.get("locale") or LOCALES.get(lang, "en_US")) + ".UTF-8"
        if not re.match(r"^[a-z]{2,3}_[A-Z]{2}\.UTF-8$", loc): loc = "en_US.UTF-8"
        self.write("/etc/default/locale", "LANG=%s\n" % loc)
        lg = os.path.join(TARGET, "etc/locale.gen")
        try:
            txt = open(lg).read() if os.path.exists(lg) else ""
            for l in ("en_US.UTF-8", loc):
                if not re.search(r"^%s " % re.escape(l), txt, re.M):
                    txt = re.sub(r"^#\s*(%s UTF-8)" % re.escape(l), r"\1", txt, flags=re.M)
                    if not re.search(r"^%s " % re.escape(l), txt, re.M): txt += "\n%s UTF-8\n" % l
            open(lg, "w").write(txt)
            chroot(["locale-gen"], check=False, timeout=300)
        except Exception as e:
            log("locale-gen skipped: %r" % (e,))
        lay = cfg.get("layout") or LAYOUTS.get(lang, "us")
        if not re.match(r"^[a-z0-9_,]+$", lay): lay = "us"
        self.write("/etc/default/keyboard", 'XKBMODEL="pc105"\nXKBLAYOUT="%s"\nXKBVARIANT=""\nXKBOPTIONS="grp:alt_shift_toggle"\nBACKSPACE="guess"\n' % lay)
        # the account (the installed system never signs in without a password: no autologin)
        groups = [g for g in DEFAULT_GROUPS if re.search(r"^%s:" % g, open(TARGET + "/etc/group").read(), re.M)]
        chroot(["useradd", "-m", "-s", "/bin/bash", "-c", cfg.get("fullname") or user, "-G", ",".join(groups), user])
        chroot(["chpasswd"], input="%s:%s\n" % (user, cfg["password"]))
        chroot(["passwd", "-l", "root"], check=False)
        # the choices of the setup pages, for LMG's own settings (the welcome page of the first start reads them too)
        home = TARGET + "/home/" + user
        st = os.stat(home)
        conf = os.path.join(home, ".config", "lmg"); os.makedirs(conf, exist_ok=True)
        sp = os.path.join(conf, "settings.json")
        try: cur = json.load(open(sp))
        except Exception: cur = {}
        ch = cfg.get("choices") or {}
        cur.update({k: bool(v) for k, v in ch.items() if k in ("light_mode", "fancy_animations", "sidebar_pinned")})
        cur["language"] = lang if lang in ("en", "fa") else "en"; cur["system_language"] = lang
        json.dump(cur, open(sp, "w"), ensure_ascii=False)
        for dp, dn, fn in os.walk(os.path.join(home, ".config")):
            for n in dn + fn:
                try: os.chown(os.path.join(dp, n), st.st_uid, st.st_gid)
                except OSError: pass
        try: os.chown(os.path.join(home, ".config"), st.st_uid, st.st_gid)
        except OSError: pass
        # a new identity for this computer
        open(TARGET + "/etc/machine-id", "w").close()
        try: os.remove(TARGET + "/var/lib/dbus/machine-id")
        except OSError: pass
        if os.path.exists(TARGET + "/etc/ssh/ssh_host_ed25519_key"):
            for f in os.listdir(TARGET + "/etc/ssh"):
                if f.startswith("ssh_host_"): os.remove(os.path.join(TARGET, "etc/ssh", f))
            chroot(["dpkg-reconfigure", "-f", "noninteractive", "openssh-server"], check=False)
        # the live-session packages are not for the installed system (removing them needs no internet)
        chroot(["apt-get", "-y", "purge", "live-boot", "live-boot-initramfs-tools", "live-config", "live-config-systemd", "live-tools", "calamares", "calamares-settings-debian"], check=False, timeout=600)
        for f in ("etc/lightdm/lightdm.conf.d/60-lmg-autologin.conf", "etc/polkit-1/rules.d/49-lmg-live.rules", "etc/X11/xorg.conf.d/50-lmg-kiosk.conf",
                  "usr/share/xsessions/lmg-installer.desktop", "usr/lib/lmg/bin/lmg-installer-session", "etc/lmg-variant"):
            try: os.remove(os.path.join(TARGET, f))
            except OSError: pass

    def boot(self):
        cfg = self.cfg; dev = cfg["disk"]
        g = TARGET + "/etc/default/grub"
        txt = open(g).read() if os.path.exists(g) else ""
        def setv(k, v):
            nonlocal txt
            if re.search(r"^%s=" % k, txt, re.M): txt = re.sub(r"^%s=.*$" % k, "%s=%s" % (k, v), txt, flags=re.M)
            else: txt += "\n%s=%s\n" % (k, v)
        setv("GRUB_DISTRIBUTOR", '"LMG OS"'); setv("GRUB_CMDLINE_LINUX_DEFAULT", '"quiet splash vt.color=0x1f panic=20 apparmor=1 security=apparmor"')
        setv("GRUB_TIMEOUT", "5" if self.other_os else "3")
        txt = re.sub(r"^GRUB_(BACKGROUND|THEME)=.*\n?", "", txt, flags=re.M)
        setv("GRUB_DISABLE_OS_PROBER", "false")                      # Windows and other Linux systems get their own lines in the boot menu
        open(g, "w").write(txt)
        self.step(86, "initramfs", "")
        chroot(["update-initramfs", "-c", "-k", "all"], timeout=1200)
        self.step(93, "bootloader", "")
        if self.uefi:
            base = ["grub-install", "--target=x86_64-efi", "--efi-directory=/boot/efi", "--bootloader-id=LMG", "--recheck"]
            if self.other_os:       # beside Windows: do not touch the fallback loader unless the firmware has no entry for us
                r = chroot(base, check=False, timeout=300)
                if r.returncode != 0: chroot(base + ["--force-extra-removable"], timeout=300)
            else:
                chroot(base + ["--force-extra-removable"], timeout=300)
        else:
            chroot(["grub-install", "--target=i386-pc", "--recheck", dev], timeout=300)
        chroot(["update-grub"], timeout=600)
        if not os.path.exists(TARGET + "/boot/grub/grub.cfg"):
            raise InstallError("the boot menu was not created")

    def store_recovery(self):
        """Keep a healthy copy of the system on the new disk: the boot menu entry "LMG OS Repair Options" starts from it (not in the online installer).
        Tries again with less spare room when the first try fails; when it still fails a marker tells LMG Repair that the copy is missing."""
        try:
            import recovery_lib as RC, lmgupgrade as LG
            last = [-1]
            def prog(p, t):
                v = 95 + int(p * 0.02)
                if v != last[0]: last[0] = v; self.progress(v, "finish", "")
            ver = LG.current_version("/") or ""
            ok, msg = RC.store_from_live(TARGET, ver, prog)
            log("recovery image: %s %s" % (ok, msg))
            if not ok and "online installer" not in msg:
                d = RC.live_dir()
                if d:
                    ok, msg = RC.store_image(d, TARGET, ver, prog, margin=200 << 20)
                    log("recovery image (second try, less spare room): %s %s" % (ok, msg))
            mark = TARGET + "/var/lib/lmg/recovery-missing"
            if RC.status(TARGET).get("present"):
                try: os.remove(mark)
                except OSError: pass
            else:
                os.makedirs(os.path.dirname(mark), exist_ok=True); open(mark, "w").write(msg or "no repair copy was stored\n")
                log("RECOVERY COPY MISSING: " + (msg or ""))
        except Exception as e:
            log("recovery image failed: %r" % (e,))

    # ---------------- all of it
    def cleanup(self):
        try: self.binds(False)
        except Exception: pass
        for m in reversed(self.mounted):
            run(["umount", "-l", m], check=False)
        self.mounted = []
        if self.src_mounted:
            run(["umount", "-l", self.src_mounted], check=False); self.src_mounted = None
        if self.luks_open:
            run(["cryptsetup", "close", "lmgroot"], check=False); self.luks_open = False

    def run_all(self):
        """Returns (True, "") or (False, reason). Always leaves nothing mounted."""
        try:
            problems = validate(self.cfg)
            if problems: raise InstallError("; ".join("%s: %s" % p for p in problems))
            self.step(1, "partition", self.cfg["disk"]); self.prepare()
            self.step(6, "format", ""); self.make_fs()
            self.mount_all()
            if self.cfg.get("net"):
                import setup_net
                self.step(10, "download", ""); setup_net.install_system(TARGET, self.cfg["net"], self.step, 10, 78)
            else:
                self.step(10, "copy", ""); self.copy_system(10, 78)
            self.step(79, "configure", ""); self.binds(True); self.configure()
            self.boot()
            self.step(95, "finish", ""); self.store_recovery()
            self.step(97, "finish", "")
            try: shutil.copy(LOG, TARGET + "/var/log/lmg-install.log")
            except Exception: pass
            self.binds(False)
            run(["sync"], check=False)
            self.step(100, "done", "")
            return True, ""
        except InstallError as e:
            log("FAILED: %s" % e); return False, str(e)
        except Exception as e:
            log("FAILED (unexpected): %r" % (e,)); return False, repr(e)
        finally:
            self.cleanup()


def install(cfg, progress=None):
    if cfg.get("mode") == "upgrade":
        import setup_upgrade
        return setup_upgrade.upgrade(cfg, progress)
    return Installer(cfg, progress).run_all()
