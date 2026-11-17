"""Wine drive letters for the computer's own disks: every disk that is mounted (a data partition, a USB stick) gets a letter, so the Windows
installers can browse it; empty leftovers (like a D: that points to nothing) are removed. Letters a person set by hand are kept."""
import os, string

SKIP_FS = {"tmpfs", "devtmpfs", "proc", "sysfs", "devpts", "cgroup", "cgroup2", "overlay", "squashfs", "securityfs", "debugfs", "tracefs", "configfs",
           "fusectl", "mqueue", "hugetlbfs", "pstore", "bpf", "autofs", "binfmt_misc", "efivarfs", "ramfs", "fuse.portal", "fuse.gvfsd-fuse", "rpc_pipefs", "nsfs"}
ROOTS = ("/media/", "/run/media/", "/mnt/")


def mounts(text=None):
    """Mounted disks the person can browse: [(mountpoint)] under /media, /run/media, /mnt."""
    if text is None:
        try:
            text = open("/proc/mounts").read()
        except OSError:
            return []
    out = []
    for line in text.splitlines():
        p = line.split()
        if len(p) < 3 or p[2] in SKIP_FS:
            continue
        mp = p[1].replace("\\040", " ")
        if mp.startswith(ROOTS) and mp not in out:
            out.append(mp)
    return sorted(out)


def sync(prefix, mount_list=None, is_mount=os.path.ismount):
    """Make <prefix>/dosdevices match the mounted disks. Returns {letter: path} after the change."""
    dd = os.path.join(prefix, "dosdevices")
    if not os.path.isdir(dd):
        return {}
    mp = mounts() if mount_list is None else mount_list
    cur = {}
    for L in string.ascii_lowercase:
        if L in "cz":
            continue
        link = os.path.join(dd, L + ":")
        if os.path.islink(link):
            tgt = os.path.realpath(link)
            try:
                empty = (not os.path.isdir(tgt)) or not os.listdir(tgt)
            except OSError:
                empty = True
            if empty and tgt not in mp and not is_mount(tgt):          # nothing there: a dead or empty letter only confuses
                try: os.remove(link)
                except OSError: pass
                continue
            cur[L] = tgt
    have = {os.path.realpath(v) for v in cur.values()}
    free = [L for L in string.ascii_lowercase if L not in "abcz" and L not in cur and not os.path.lexists(os.path.join(dd, L + ":"))]
    free = [L for L in free if L >= "e"] or free
    for m in mp:
        if os.path.realpath(m) in have or not free:
            continue
        L = free.pop(0)
        try:
            os.symlink(m, os.path.join(dd, L + ":"))
            cur[L] = m
        except OSError:
            pass
    return cur
