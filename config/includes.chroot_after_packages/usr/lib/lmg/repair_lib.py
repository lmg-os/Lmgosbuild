"""LMG Repair engine: put healthy system files (from the live image / recovery image) over an installed LMG OS whose files are damaged.
Accounts, /home, passwords, network, settings and the user's own programs are never touched (same rules as LMG Upgrade).
progress(pct, key, text) - key is one of: open check files packages bootfiles bootloader done."""
import json, os, re, shutil, subprocess, sys, time
sys.path.insert(0, "/usr/lib/lmg")
import lmgupgrade as G
import recovery_lib as R

def sh(cmd, **kw): return subprocess.run(cmd, capture_output=True, text=True, **kw)

def cmdline_root():
    """The installed system's device when started from the boot menu entry 'LMG OS Repair Options' (lmg.root=UUID=...)."""
    try: m = re.search(r"lmg\.root=(\S+)", open("/proc/cmdline").read())
    except OSError: return None
    if not m: return None
    v = m.group(1); dev = sh(["findfs", v]).stdout.strip() if "=" in v else v
    return dev or None

def is_recovery_boot():
    try: c = open("/proc/cmdline").read()
    except OSError: return False
    return "lmg.recovery" in c or "lmg.repair" in c

def is_safe_mode():
    try: return "lmg.safe" in open("/proc/cmdline").read()
    except OSError: return False

def find_installs():
    import setup_upgrade as U
    return U.find_installs()

def parent_disk(dev):
    import setup_engine as E
    return E.parent_disk(dev)

def repair_files(src, target, progress=None, verify=True):
    """Healthy files over the installed ones; with verify the contents are compared, so damaged files with the right size are found too."""
    G.VERIFY = bool(verify)
    try: return G.upgrade_tree(src, target, progress, backup_dir=os.path.join(target, "var/lib/lmg/repair-backup"))
    finally: G.VERIFY = False

def reinstall_bootloader(target, dev, uefi=None):
    """grub-install again (boot sector / EFI entry), then a fresh menu. Returns (ok, message)."""
    uefi = os.path.isdir("/sys/firmware/efi") if uefi is None else uefi
    if uefi:
        base = ["grub-install", "--target=x86_64-efi", "--efi-directory=/boot/efi", "--bootloader-id=LMG", "--recheck"]
        r = sh(["chroot", target] + base, timeout=300)
        if r.returncode != 0: r = sh(["chroot", target] + base + ["--force-extra-removable"], timeout=300)
    else:
        disk = parent_disk(dev)
        r = sh(["chroot", target, "grub-install", "--target=i386-pc", "--recheck", disk], timeout=300)
    if r.returncode != 0: return False, (r.stderr or r.stdout).strip()[-300:]
    sh(["chroot", target, "update-grub"], timeout=600)
    return True, ""

def check_disk(dev, progress=None):
    """File system check of an unmounted ext2/3/4 partition. Returns (ok, text)."""
    if sh(["findmnt", "-rn", "--source", dev]).stdout.strip(): return True, "mounted: skipped"
    fs = sh(["blkid", "-o", "value", "-s", "TYPE", dev]).stdout.strip()
    if fs not in ("ext2", "ext3", "ext4"): return True, "not checked (%s)" % (fs or "unknown")
    r = sh(["e2fsck", "-fp", dev], timeout=3600)
    return r.returncode in (0, 1, 2), (r.stdout + r.stderr).strip()[-300:]

def run_repair(dev, progress, verify=True, rebuild_boot=True, allow_older=False):
    """The whole repair of the installed system on dev. Returns (ok, message). progress(pct, key, text)."""
    import setup_upgrade as U
    prog = progress or (lambda p, k, t: None)
    src, srcm = G.live_source(); mounted = []
    if not src: return False, "The healthy system image was not found. Start the repair from the LMG OS USB stick again (without removing it); if you started it through Ventoy or from an ISO file, write the ISO to the stick directly."
    try:
        prog(1, "check", ""); ok, txt = check_disk(dev); G.log("repair fsck %s: %s" % (dev, txt))
        if not ok: return False, "The disk has errors that could not be fixed automatically:\n" + txt
        prog(5, "open", ""); mounted = U.mount_target(dev); T = U.TARGET
        if not G.is_lmg_root(T): return False, "This is not an LMG OS."
        old_v, new_v = G.current_version(T), G.current_version(src)
        if not allow_older and old_v and new_v and G.is_newer(old_v, new_v):
            return False, "The repair image (%s) is older than the installed system (%s). Use the newest USB stick or recovery image." % (new_v, old_v)
        prog(10, "files", "")
        st = repair_files(src, T, lambda p, t: prog(10 + int(p * 0.65), "files", t), verify)
        prog(76, "packages", ""); G.finish_packages(T)
        pkgs, pkmsg = repair_packages(T, lambda t: prog(78, "packages", t))
        if pkgs: G.finish_packages(T)
        if rebuild_boot:
            prog(82, "bootfiles", "")
            rep = []
            if not G.boot_files(T, lambda p, t: prog(82 + int(p * 0.10), "bootfiles", t), rep, strict=True):
                return False, "The computer would still not start (" + "; ".join(rep or ["no kernel found"]) + "). The details are in /var/log/lmg-update.log of the installed system."
            prog(93, "bootloader", ""); ok, msg = reinstall_bootloader(T, dev)
            if not ok: G.log("repair: bootloader: " + msg)
        R.reset_boot_counter(T)
        if old_v != new_v:   # the repair brought a different version: treat it like an upgrade (welcome screen once, history, per-user settings brought up to date at sign-in)
            try:
                G.write_marker(T, old_v, new_v); U.queue_welcome(T)
                G.write_json(T + "/var/lib/lmg/update-result.json", {"kind": "upgrade", "ok": True, "message": "", "from": old_v, "to": new_v, "ts": int(time.time())})
            except Exception as e: G.log("repair: upgrade markers: %r" % (e,))
        try:
            os.makedirs(T + "/var/lib/lmg", exist_ok=True)
            json.dump({"ts": int(time.time()), "from": old_v, "image": new_v, "files": st}, open(T + "/var/lib/lmg/repair-history.json", "w"))
        except OSError: pass
        prog(100, "done", "")
        return True, pkmsg
    except Exception as e:
        G.log("repair failed: %r" % (e,)); return False, str(e)
    finally:
        U.umount_target(mounted); G.umount_all(srcm)

def parse_verify(out):
    """Files that `dpkg --verify` reports as damaged: deleted, or changed program/library files. A changed configuration file (flag c) is the user's own edit, so it counts only when it is gone."""
    bad = []
    for l in out.splitlines():
        parts = l.split()
        if not parts or not parts[-1].startswith("/"): continue
        flags = l[:l.rfind(parts[-1])]
        if " c " in " " + flags.strip() + " " and parts[0] != "missing": continue
        bad.append(parts[-1])
    return bad

def owning_packages(T, files, run=None):
    run = run or (lambda c: sh(["chroot", T] + c).stdout)
    pk = set()
    for i in range(0, len(files), 150):
        for l in run(["dpkg-query", "-S"] + files[i:i + 150]).splitlines():
            if ": /" in l:
                for n in l.split(": /")[0].split(","): pk.add(n.strip().split(":")[0])
    return sorted(pk)

def repair_packages(T, progress=None):
    """Damaged files that the healthy image does not contain (programs the user installed, drivers, extra packages): found with the package database and put back by re-installing those packages. Needs the internet. Returns (damaged package names, still_broken_message or "")."""
    r = subprocess.run(["chroot", T, "dpkg", "--verify"], capture_output=True, text=True, timeout=1800)
    files = parse_verify(r.stdout)
    pk = owning_packages(T, files) if files else []
    G.log("repair: %d damaged package files, packages: %s" % (len(files), " ".join(pk)))
    if not pk: return [], ""
    if progress: progress("Re-installing %d damaged packages" % len(pk))
    rs = os.path.join(T, "etc/resolv.conf")
    if not os.path.exists(rs) or os.path.islink(rs) and not os.path.exists(os.path.realpath(rs)):
        try:
            if os.path.islink(rs): os.remove(rs)
            shutil.copy("/etc/resolv.conf", rs)
        except Exception as e: G.log("repair: resolv.conf: %r" % (e,))
    env = dict(os.environ, DEBIAN_FRONTEND="noninteractive", LC_ALL="C")
    subprocess.run(["chroot", T, "apt-get", "update"], capture_output=True, text=True, timeout=600, env=env)
    r = subprocess.run(["chroot", T, "apt-get", "install", "--reinstall", "-y", "--no-install-recommends", "-o", "Dpkg::Options::=--force-confmiss", "-o", "Dpkg::Options::=--force-confnew"] + pk,
                       capture_output=True, text=True, timeout=3600, env=env)
    G.log("repair: reinstall rc=%d %s" % (r.returncode, (r.stderr or r.stdout)[-400:]))
    if r.returncode != 0:
        return pk, "Some programs could not be re-installed (is the internet connected?): " + ", ".join(pk[:12])
    return pk, ""

def bootloader_only(dev, progress=None):
    import setup_upgrade as U
    prog = progress or (lambda p, k, t: None); mounted = []
    try:
        prog(10, "open", ""); mounted = U.mount_target(dev)
        prog(40, "bootloader", ""); ok, msg = reinstall_bootloader(U.TARGET, dev)
        if ok: R.reset_boot_counter(U.TARGET); prog(100, "done", "")
        return ok, msg
    except Exception as e: return False, str(e)
    finally: U.umount_target(mounted)

def terminal_in_system(dev):
    """Open a root shell inside the installed system. Returns the command list for a terminal, after mounting it (left mounted)."""
    import setup_upgrade as U
    U.mount_target(dev)
    return ["xfce4-terminal", "--title", "LMG OS (installed system)", "-e", "chroot %s /bin/bash -l" % U.TARGET]


SCAN_SKIP = {"windows", "program files", "program files (x86)", "programdata", "$recycle.bin", "system volume information", "proc", "sys", "dev", "run", "usr", "lib", "lib64",
             "bin", "sbin", "etc", "var", "boot", "snap", "node_modules", ".cache", ".git", "appdata", "lost+found"}

def _dirs_below(root, depth=3, limit=4000):
    out = [root]; stack = [(root, 0)]
    while stack and len(out) < limit:
        d, n = stack.pop()
        if n >= depth: continue
        try: names = os.listdir(d)
        except OSError: continue
        for x in names:
            p = os.path.join(d, x)
            if x.lower() in SCAN_SKIP or not os.path.isdir(p) or os.path.islink(p): continue
            if len(out) >= limit: break
            out.append(p); stack.append((p, n + 1))
    return out

def scan_backups(dev, base="/run/lmg/scan"):
    """Looks for LMG backups everywhere a person could have put one: the home folders of the installed system, and every other drive/partition (opened read-only for a moment,
    Windows drives included). Returns (found, mounts): found = [{path, date, host, homes, bytes, dev, rel}] newest first; mounts must be undone with unscan()."""
    import backup_lib as B, setup_upgrade as U
    found, mounts, seen = [], [], set()
    def collect(root, dv, relroot=""):
        for d in _dirs_below(root):
            for b in B.find_backups([d]):
                if b["path"] in seen: continue
                seen.add(b["path"]); b["dev"] = dv; b["rel"] = os.path.relpath(b["path"], relroot) if (dv == dev and relroot) else ""; found.append(b)
    m = []
    try:
        m = U.mount_target(dev)
        for h in [U.TARGET + "/root"] + [os.path.join(U.TARGET, "home", d) for d in (os.listdir(U.TARGET + "/home") if os.path.isdir(U.TARGET + "/home") else [])]:
            if os.path.isdir(h): collect(h, dev, U.TARGET)
    except Exception as e: G.log("scan backups (installed): %r" % (e,))
    finally:
        try: U.umount_target(m)
        except Exception: pass
    out = sh(["lsblk", "-rno", "NAME,FSTYPE,MOUNTPOINT,TYPE"]).stdout
    for l in out.splitlines():
        p = l.split(" ")
        if len(p) < 4 or p[3] not in ("part", "disk", "crypt", "lvm") or not p[1] or p[2] or "/dev/" + p[0] == dev or p[1] in ("swap", "crypto_LUKS", "squashfs", "iso9660"): continue
        mp = os.path.join(base, p[0]); os.makedirs(mp, exist_ok=True)
        fs = "ntfs3" if p[1] == "ntfs" else p[1]
        if sh(["mount", "-t", fs, "-o", "ro", "/dev/" + p[0], mp]).returncode == 0: mounts.append(mp); collect(mp, "/dev/" + p[0])
    for d in ("/media", "/run/media", "/mnt"):                       # drives that are already open (USB sticks)
        if os.path.isdir(d): collect(d, "")                          # collect() already looks 3 folders deep (a full os.walk of a big drive took minutes)
    found.sort(key=lambda r: -r["date"])
    return found, mounts

def unscan(mounts):
    for m in reversed(mounts): sh(["umount", "-l", m])
