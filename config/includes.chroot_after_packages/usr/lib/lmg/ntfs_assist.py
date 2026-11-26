"""Windows (NTFS) drives that Windows did not close properly. Linux refuses to open such a drive for writing ("wrong fs type, bad superblock"), which looks like a broken
disk to a normal user. This finds those drives, and offers: open read-only right now (always safe), or repair so it can be edited (not while Windows is hibernated)."""
import json, os, struct, subprocess

STATE = "/run/lmg/ntfs-state.json"

def _read(f, off, n): f.seek(off); return f.read(n)

def volume_dirty(path):
    """Reads the NTFS 'volume is dirty' flag from $Volume (record 3 of the MFT). Returns (dirty, byte offset of the flags) or None when this is not NTFS / unreadable."""
    try:
        with open(path, "rb") as f:
            b = _read(f, 0, 512)
            if b[3:11] != b"NTFS    ": return None
            bps, spc = struct.unpack_from("<HB", b, 0x0B); mft = struct.unpack_from("<Q", b, 0x30)[0]; c = struct.unpack_from("<b", b, 0x40)[0]
            rec = (2 ** -c) if c < 0 else c * bps * spc
            if not (bps and spc and 256 <= rec <= 65536): return None
            base = mft * bps * spc + 3 * rec; r = bytearray(_read(f, base, rec))
    except (OSError, struct.error): return None
    if r[:4] != b"FILE": return None
    uo, uc = struct.unpack_from("<HH", r, 4)
    for i in range(1, uc):                                                   # undo the "update sequence" markers NTFS puts at the end of every 512 bytes
        p = i * 512 - 2
        if p + 2 <= len(r): r[p:p + 2] = r[uo + 2 * i:uo + 2 * i + 2]
    a = struct.unpack_from("<H", r, 0x14)[0]
    while a + 8 <= len(r):
        t, ln = struct.unpack_from("<II", r, a)
        if t == 0xFFFFFFFF or ln == 0: break
        if t == 0x70 and r[a + 8] == 0:                                      # $VOLUME_INFORMATION, resident
            vo = struct.unpack_from("<H", r, a + 0x14)[0]; fo = a + vo + 10
            return bool(struct.unpack_from("<H", r, fo)[0] & 1), base + fo
        a += ln
    return None

def hibernated(mountpoint):
    """Windows 'Fast Startup' / hibernation leaves hiberfil.sys that starts with a marker. Writing to such a drive can destroy data."""
    try:
        for n in os.listdir(mountpoint):
            if n.lower() == "hiberfil.sys":
                with open(os.path.join(mountpoint, n), "rb") as f: return f.read(4).lower() in (b"hibr", b"rstr")
    except OSError: pass
    return False

def _mounts():
    try: return {l.split()[0] for l in open("/proc/mounts")}
    except OSError: return set()

def ntfs_partitions():
    out = subprocess.run(["lsblk", "-rno", "NAME,FSTYPE,LABEL,SIZE,UUID"], capture_output=True, text=True).stdout
    res = []
    for l in out.splitlines():
        p = l.split(" ")
        if len(p) >= 2 and p[1] in ("ntfs", "ntfs3"): res.append({"dev": "/dev/" + p[0], "label": p[2].replace("\\x20", " ") if len(p) > 2 else "", "size": p[3] if len(p) > 3 else "", "uuid": p[4] if len(p) > 4 else ""})
    return res

def probe_hibernated(dev):
    """Looks at hiberfil.sys through a short read-only mount (a dirty drive can always be mounted read-only)."""
    mp = "/run/lmg/ntfs-probe"; os.makedirs(mp, exist_ok=True)
    if subprocess.run(["mount", "-t", "ntfs3", "-o", "ro,nosuid,nodev,noexec", dev, mp], capture_output=True).returncode: return True      # cannot look: be careful
    try: return hibernated(mp)
    finally: subprocess.run(["umount", mp], capture_output=True)

def scan():
    mounted = _mounts(); res = []
    for p in ntfs_partitions():
        if p["dev"] in mounted: continue
        d = volume_dirty(p["dev"])
        if d and d[0]: res.append(dict(p, dirty=True, hibernated=probe_hibernated(p["dev"])))
    os.makedirs("/run/lmg", exist_ok=True); tmp = STATE + ".new"; json.dump(res, open(tmp, "w")); os.chmod(tmp, 0o644); os.replace(tmp, STATE)
    return res

def load():
    try: return json.load(open(STATE))
    except Exception: return []

def repair(dev):
    """(ok, message). Clears the 'dirty' mark with ntfsfix. Refused while Windows is hibernated, and for anything that is not a listed NTFS partition."""
    if dev not in {p["dev"] for p in ntfs_partitions()}: return False, "not an NTFS partition"
    if dev in _mounts(): return False, "the drive is in use"
    if probe_hibernated(dev): return False, "Windows is hibernated or in Fast Startup on this drive. Start Windows, turn Fast Startup off and shut down completely."
    r = subprocess.run(["ntfsfix", "-d", dev], capture_output=True, text=True)
    d = volume_dirty(dev)
    return (r.returncode == 0 and not (d and d[0])), (r.stdout + r.stderr).strip()[-300:]
