"""LMG Repair engine: put healthy system files (from the live image / recovery image) over an installed LMG OS whose files are damaged.
Accounts, /home, passwords, network, settings and the user's own programs are never touched (same rules as LMG Upgrade).
progress(pct, key, text) - key is one of: open check files packages bootfiles bootloader done."""
import json, os, re, subprocess, sys, time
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
    if not src: return False, "The healthy system image was not found."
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
        if rebuild_boot:
            prog(82, "bootfiles", "")
            if not G.boot_files(T, lambda p, t: prog(82 + int(p * 0.10), "bootfiles", t)): return False, "No kernel was found after the repair."
            prog(93, "bootloader", ""); ok, msg = reinstall_bootloader(T, dev)
            if not ok: G.log("repair: bootloader: " + msg)
        R.reset_boot_counter(T)
        try:
            os.makedirs(T + "/var/lib/lmg", exist_ok=True)
            json.dump({"ts": int(time.time()), "from": old_v, "image": new_v, "files": st}, open(T + "/var/lib/lmg/repair-history.json", "w"))
        except OSError: pass
        prog(100, "done", "")
        return True, ""
    except Exception as e:
        G.log("repair failed: %r" % (e,)); return False, str(e)
    finally:
        U.umount_target(mounted); G.umount_all(srcm)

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
