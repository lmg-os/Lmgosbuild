"""LMG OS installer: upgrade an LMG OS that is already installed on this computer (files, accounts and programs stay).

This is the same data-preserving upgrade as the boot-time one (lmgupgrade.upgrade_tree), driven by the installer pages.
"""
import json, os, subprocess, sys, time
sys.path.insert(0, "/usr/lib/lmg")
import lmgupgrade as G
from setup_engine import log, InstallError

PROBE = "/run/lmg/probe"
TARGET = os.environ.get("LMG_SETUP_UPGRADE_TARGET", "/run/lmg/upgrade-target")
FS_OK = ("ext4", "ext3", "ext2", "btrfs", "xfs", "f2fs")


def sh(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def list_partitions():
    r = sh(["lsblk", "-J", "-p", "-o", "NAME,FSTYPE,TYPE,SIZE,LABEL,MOUNTPOINT"])
    out = []
    def walk(nodes):
        for n in nodes or []:
            out.append(n); walk(n.get("children"))
    try: walk(json.loads(r.stdout).get("blockdevices"))
    except Exception: pass
    return out


def encrypted():
    return [p["name"] for p in list_partitions() if p.get("fstype") == "crypto_LUKS"]


def unlock(passphrase):
    """Open every LUKS partition that accepts this passphrase. Returns how many were opened."""
    n = 0
    for p in list_partitions():
        if p.get("fstype") == "crypto_LUKS":
            name = "lmgprobe_" + os.path.basename(p["name"])
            if os.path.exists("/dev/mapper/" + name): n += 1; continue
            r = subprocess.run(["cryptsetup", "open", p["name"], name, "--key-file", "-"], input=passphrase, text=True, capture_output=True)
            if r.returncode == 0: n += 1
    sh(["vgchange", "-ay"])
    return n


def find_installs():
    """[{dev, version, host, size, newer}] for every partition holding an LMG OS that this image can upgrade."""
    sh(["vgchange", "-ay"])
    src, srcm = G.live_source()
    new_ver = G.current_version(src) if src else None
    G.umount_all(srcm)
    found = []
    for p in list_partitions():
        dev, fs = p.get("name"), p.get("fstype")
        if fs not in FS_OK or p.get("type") == "loop" or p.get("mountpoint") == "/":
            continue
        already = p.get("mountpoint")
        mp = already or (PROBE + "/" + os.path.basename(dev))
        if not already:
            os.makedirs(mp, exist_ok=True)
            if sh(["mount", "-o", "ro", dev, mp]).returncode != 0:
                continue
        try:
            if G.is_lmg_root(mp):
                try: host = open(mp + "/etc/hostname").read().strip()
                except Exception: host = ""
                ver = G.current_version(mp) or "1.0"
                found.append({"dev": dev, "version": ver, "host": host, "size": p.get("size", ""), "new": new_ver or "",
                              "newer": bool(new_ver and G.is_newer(new_ver, ver))})
        finally:
            if not already:
                sh(["umount", "-l", mp])
    return found


def mount_target(dev):
    """Mount the installed system read-write plus the partitions its fstab needs for booting (/boot, /boot/efi...)."""
    os.makedirs(TARGET, exist_ok=True)
    cur = sh(["findmnt", "-rn", "-o", "TARGET", "--source", dev]).stdout.split()
    if cur:                      # LMG Repair from the recovery image: the installed system's disk is already mounted (it holds the image)
        sh(["mount", "-o", "remount,rw", cur[0]]); r = sh(["mount", "--bind", cur[0], TARGET])
    else:
        sh(["umount", dev]); r = sh(["mount", dev, TARGET])
    if r.returncode != 0: raise InstallError("Could not open the installed system: " + r.stderr.strip())
    mounted = [TARGET]
    try: lines = open(TARGET + "/etc/fstab").read().splitlines()
    except Exception: lines = []
    for l in lines:
        f = l.split()
        if len(f) < 3 or l.lstrip().startswith("#") or f[1] in ("/", "none", "swap") or f[2] in ("swap", "tmpfs", "nfs", "cifs"):
            continue
        if not f[1].startswith(("/boot", "/usr", "/var", "/opt", "/etc")) or "/home" in f[1]:
            continue
        spec = sh(["findfs", f[0]]).stdout.strip() if "=" in f[0] else f[0]
        if not spec: continue
        mp = TARGET + f[1]; os.makedirs(mp, exist_ok=True)
        if sh(["mount", spec, mp]).returncode == 0: mounted.append(mp)
    for b in ("dev", "proc", "sys", "run"):
        os.makedirs(TARGET + "/" + b, exist_ok=True)
        if sh(["mount", "--rbind", "/" + b, TARGET + "/" + b]).returncode == 0:
            sh(["mount", "--make-rslave", TARGET + "/" + b])      # private copy: unmounting it later must NOT unmount the live /dev/pts, /proc... (that broke every terminal)
            mounted.append(TARGET + "/" + b)
    return mounted


def umount_target(mounted):
    sh(["sync"])
    for m in reversed(mounted):
        sh(["umount", "-R", "-l", m])


def queue_welcome(target):
    """After an upgrade every existing user gets the first-run welcome once."""
    try: homes = [os.path.join(target, "home", d) for d in os.listdir(os.path.join(target, "home"))]
    except OSError: return
    for h in homes:
        try:
            st = os.stat(h)
            d = os.path.join(h, ".config", "lmg"); os.makedirs(d, exist_ok=True)
            with open(os.path.join(d, "oobe-pending"), "w") as f: f.write('{"kind": "upgrade", "version": "%s"}\n' % (G.current_version("/") or "1.2"))
            try: os.remove(os.path.join(d, "first-run-done"))
            except OSError: pass
            for p in (os.path.join(h, ".config"), d, os.path.join(d, "oobe-pending")): os.chown(p, st.st_uid, st.st_gid)
        except Exception as e:
            log("welcome marker failed for %s: %r" % (h, e))


def upgrade(cfg, progress):
    """Returns (ok, message). progress(pct, key, text)."""
    prog = progress or (lambda p, k, t: None)
    dev = cfg["dev"]
    src, srcm = G.live_source()
    if not src: return False, "The new system image was not found on this USB drive."
    new_ver = G.current_version(src)
    mounted = []
    try:
        prog(1, "open", "")
        mounted = mount_target(dev)
        old_ver = G.current_version(TARGET)
        if not G.is_lmg_root(TARGET): return False, "This is not an LMG OS."
        need = G.MIN_FREE      # 3 GB for the files + about 2 GB for the repair copy
        if G.free_bytes(TARGET) < need:
            return False, "Not enough free space on the installed system: about %d MB are needed, %d MB are free." % (need // 2 ** 20, G.free_bytes(TARGET) // 2 ** 20)
        try:                      # FIRST: the healthy bootable copy of the new image goes onto the disk (renewed with every upgrade)
            import recovery_lib as RC
            ok, msg = RC.store_from_live(TARGET, new_ver or "", lambda p, t: prog(2 + int(p * 0.18), "copy", t))
            log("recovery image (before upgrade): %s %s" % (ok, msg))
        except Exception as e:
            log("recovery image failed: %r" % (e,))
        G.upgrade_tree(src, TARGET, lambda p, t: prog(20 + int(p * 0.40), "copy", t), backup_dir=TARGET + "/var/lib/lmg/upgrade-backup")
        prog(60, "bootfiles", "")
        if not G.boot_files(TARGET, lambda p, t: prog(60 + int(p * 0.15), "bootfiles", t)):
            return False, "No kernel was found after the upgrade."
        prog(76, "optimize", "")
        prog(94, "optimize", "")
        G.optimize(TARGET, budget=120)
        G.write_marker(TARGET, old_ver, new_ver)
        queue_welcome(TARGET)
        G.write_json(TARGET + "/var/lib/lmg/update-result.json", {"kind": "upgrade", "ok": True, "message": "", "from": old_ver, "to": new_ver, "ts": int(time.time())})
        prog(100, "done", "")
        return True, ""
    except Exception as e:
        log("upgrade failed: %r" % e)
        return False, str(e)
    finally:
        umount_target(mounted)
        G.umount_all(srcm)
