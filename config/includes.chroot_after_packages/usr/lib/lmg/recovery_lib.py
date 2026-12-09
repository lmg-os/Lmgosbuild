"""LMG OS recovery image: a healthy copy of the system (the ISO's squashfs + kernel + initrd) kept on the installed disk in /lmg-recovery.
The boot menu entry "LMG OS Repair Options" starts it as a live system; LMG Repair then replaces damaged system files with the files of this copy.
Everything takes explicit roots so it can be tested on fake directory trees."""
import glob, json, os, shutil, subprocess, sys, time

DIR = "lmg-recovery"
LIVE_DIRS = ("/run/live/medium/live", "/usr/lib/live/mount/medium/live", "/lib/live/mount/medium/live")
LOG = os.environ.get("LMG_LOG", "/var/log/lmg-recovery.log")

def log(msg):
    try:
        with open(LOG, "a") as f: f.write("%s %s\n" % (time.strftime("%F %T"), msg))
    except OSError: pass

def live_dir(mounts="/proc/mounts", extra=()):
    """The live/ folder of the medium the running live system came from (USB stick, the ISO file found with findiso=, or the recovery image), or None.
    The usual places first; then every mounted medium (iso9660/udf/loop/vfat/exfat/ntfs/ext4...) that has live/filesystem.squashfs."""
    for d in tuple(extra) + LIVE_DIRS:
        if os.path.exists(os.path.join(d, "filesystem.squashfs")): return d
    try:
        for ln in open(mounts):
            p = ln.split()
            if len(p) < 3: continue
            mp = p[1].replace("\\040", " ")
            if mp.startswith(("/proc", "/sys", "/dev", "/run/user")) and not mp.startswith("/run/live"): continue
            d = os.path.join(mp, "live")
            if os.path.exists(os.path.join(d, "filesystem.squashfs")) and not mp.startswith(("/target", "/mnt/lmg", "/run/lmg/newos")): return d
    except OSError: pass
    return None

def _pick(d, pat):
    plain = os.path.join(d, pat)
    if os.path.exists(plain): return plain
    c = sorted(glob.glob(plain + "*"))
    return c[-1] if c else None

def image_files(src_dir):
    """(squashfs, kernel, initrd) of a live/ folder, or None when one is missing."""
    sq = os.path.join(src_dir, "filesystem.squashfs")
    k, i = _pick(src_dir, "vmlinuz"), _pick(src_dir, "initrd.img") or _pick(src_dir, "initrd")
    return (sq, k, i) if os.path.exists(sq) and k and i else None

def image_dir(root="/"): return os.path.join(root, DIR)

def status(root="/"):
    d = image_dir(root)
    try: meta = json.load(open(os.path.join(d, "meta.json")))
    except Exception: return {"present": False}
    ok = all(os.path.exists(os.path.join(d, n)) and os.path.getsize(os.path.join(d, n)) == meta.get("sizes", {}).get(n, -1) for n in ("filesystem.squashfs", "vmlinuz", "initrd.img"))
    return {"present": ok, "version": meta.get("version", ""), "date": meta.get("date", 0), "size": sum(meta.get("sizes", {}).values())}

def _free(path):
    s = os.statvfs(path); return s.f_bavail * s.f_frsize

def _copy(src, dst, done0, total, progress, chunk=8 << 20):
    done = done0
    with open(src, "rb") as a, open(dst, "wb") as b:
        while True:
            buf = a.read(chunk)
            if not buf: break
            b.write(buf); done += len(buf)
            if progress: progress(100.0 * done / max(1, total), "")
        b.flush(); os.fsync(b.fileno())
    return done

def store_image(src_dir, root="/", version="", progress=None, margin=1 << 30):
    """Copy the healthy system image from src_dir (a live/ folder) to <root>/lmg-recovery. Returns (ok, message).
    The old copy stays until the new one is complete (it is removed first only when the disk could not hold both)."""
    files = image_files(src_dir)
    if not files: return False, "no system image in " + src_dir
    names = ("filesystem.squashfs", "vmlinuz", "initrd.img")
    sizes = {n: os.path.getsize(f) for n, f in zip(names, files)}; need = sum(sizes.values())
    dst = image_dir(root); tmp = dst + ".new"
    os.makedirs(root, exist_ok=True); shutil.rmtree(tmp, ignore_errors=True)
    old = sum(os.path.getsize(os.path.join(dst, n)) for n in names if os.path.exists(os.path.join(dst, n)))
    free = _free(root)
    if free < need + margin:
        if free + old >= need + margin: shutil.rmtree(dst, ignore_errors=True)
        else:
            m = "not enough free space for the recovery image (%d MB needed, %d MB free)" % (need >> 20, free >> 20); log(m); return False, m
    os.makedirs(tmp)
    try:
        done = 0
        for n, f in zip(names, files): done = _copy(f, os.path.join(tmp, n), done, need, progress)
        with open(os.path.join(tmp, "meta.json"), "w") as f: json.dump({"version": version, "date": int(time.time()), "sizes": sizes}, f)
        shutil.rmtree(dst, ignore_errors=True); os.replace(tmp, dst)
    except Exception as e:
        shutil.rmtree(tmp, ignore_errors=True); log("store failed: %r" % (e,)); return False, repr(e)
    log("stored recovery image %s (%d MB) in %s" % (version, need >> 20, dst))
    update_menu(root)
    return True, ""

def update_menu(root="/"):
    """New boot menu so that "LMG OS Repair Options" shows up (only where a boot menu exists)."""
    if not os.path.exists(os.path.join(root, "boot/grub/grub.cfg")): return False
    cmd = ["update-grub"] if root == "/" else ["chroot", root, "update-grub"]
    try: return subprocess.run(cmd, capture_output=True, timeout=600).returncode == 0
    except Exception as e: log("update-grub: %r" % (e,)); return False

def store_from_live(root, version="", progress=None):
    """Installer / repair: copy the image of the running live medium (not available in the online installer: it has no squashfs)."""
    d = live_dir()
    if not d: return False, "this medium has no system image (online installer)"
    return store_image(d, root, version, progress)

def inject_counter(cfg, uuid):
    """grub.cfg text -> the same text where every menu entry that starts THIS system (linux line with root=UUID=<uuid>) first calls lmg_bump.
    Entries of Windows, other Linux systems and of the repair environment are not touched."""
    lines = cfg.split("\n"); out = []; i = 0; n = 0
    while i < len(lines):
        ln = lines[i]; st = ln.lstrip()
        if st.startswith("menuentry ") and st.rstrip().endswith("{"):
            ind = ln[:len(ln) - len(st)]; j = i + 1
            while j < len(lines) and lines[j].rstrip() != ind + "}": j += 1
            block = lines[i:j + 1]
            text = "\n".join(block)
            if j < len(lines) and ("root=UUID=%s" % uuid) in text and "lmg.recovery" not in text and "\tlinux" in text.replace("    ", "\t") and "lmg_bump" not in text:
                out.append(ln); out.append(ind + "\tlmg_bump"); out += block[1:]; n += 1
            else: out += block
            i = j + 1; continue
        out.append(ln); i += 1
    return "\n".join(out), n

def grubenv(root="/"): return os.path.join(root, "boot/grub/grubenv")

def set_env(vals, root="/"):
    """Write values into GRUB's environment block (boot counter, safe-graphics request)."""
    for tool in ("grub-editenv", "grub2-editenv"):
        if shutil.which(tool):
            r = subprocess.run([tool, grubenv(root), "set"] + ["%s=%s" % kv for kv in vals.items()], capture_output=True, text=True)
            return r.returncode == 0
    return False

def reset_boot_counter(root="/"): return set_env({"lmg_try": "0", "lmg_safe": ""}, root)
def request_safe_graphics(root="/"): return set_env({"lmg_safe": "1"}, root)

if __name__ == "__main__" and len(sys.argv) == 4 and sys.argv[1] == "inject":
    try:
        path = sys.argv[2]; text = open(path).read(); new, n = inject_counter(text, sys.argv[3])
        if n and new != text:
            open(path + ".tmp", "w").write(new); os.replace(path + ".tmp", path)
    except Exception as e: log("inject: %r" % (e,))

def store_from_mounted_upgrade(base="/run/lmg/newos", root="/"):
    """During an LMG Upgrade started by an OLDER version (which cannot make the repair copy itself): that old program runs update-grub from the
    already-replaced files, so this new code gets a chance while the new image is still mounted. Stores the copy once; returns True when stored."""
    live = os.path.join(base, "iso", "live")
    if not image_files(live) or status(root).get("present"): return False
    ver = ""
    try:
        import lmgupgrade; ver = lmgupgrade.current_version(os.path.join(base, "root")) or ""
    except Exception: pass
    ok, msg = store_image(live, root, ver)
    log("recovery image during upgrade by older version: %s %s" % (ok, msg))
    return ok

if __name__ == "__main__" and len(sys.argv) == 2 and sys.argv[1] == "store-mounted-upgrade":
    try: store_from_mounted_upgrade()
    except Exception as e: log("store-mounted-upgrade: %r" % (e,))
