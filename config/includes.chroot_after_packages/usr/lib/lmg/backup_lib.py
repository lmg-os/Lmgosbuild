"""LMG Backup: a .tar.gz of the user's files and settings (lmg-backup-<name>-<date>.tar.gz) with progress, listing and a safe restore.
Used by the Control Panel (make a backup) and by LMG Repair (restore one). Pure Python; every path is explicit so it is testable."""
import json, os, socket, subprocess, tarfile, time

META = "lmg-backup.json"
SKIP_DIRS = (".cache", ".local/share/Trash", ".thumbnails", ".npm/_cacache", ".gradle/caches", "node_modules/.cache", ".local/share/Steam/steamapps")
PREFIX = "lmg-backup-"
ALLOWED_RESTORE = ("home/", "root/", "var/lib/lmg/", "etc/lmg-backup/")

def _skipped(rel):
    return any(rel == s or rel.startswith(s + "/") for s in SKIP_DIRS)

def collect(homes):
    """[(abs_path, arcname, size)] for every file below the given home folders, without caches and trash."""
    out = []
    for h in homes:
        base = os.path.basename(h.rstrip("/"))
        arc_root = "root" if h.rstrip("/") == "/root" else "home/" + base
        for dp, dn, fn in os.walk(h):
            rel_dir = os.path.relpath(dp, h); rel_dir = "" if rel_dir == "." else rel_dir
            dn[:] = [d for d in dn if not _skipped(os.path.join(rel_dir, d)) and not os.path.ismount(os.path.join(dp, d))]
            for name in fn + [d for d in dn if os.path.islink(os.path.join(dp, d))]:
                p = os.path.join(dp, name)
                try: size = os.lstat(p).st_size
                except OSError: continue
                out.append((p, os.path.join(arc_root, rel_dir, name).replace("/./", "/"), size))
    return out

def default_name():
    return "%s%s-%s.tar.gz" % (PREFIX, socket.gethostname() or "lmg", time.strftime("%Y%m%d-%H%M"))

def create(dest_dir, homes, progress=None, name=None, extra=None, level=3):
    """Write the backup into dest_dir. progress(pct, text). Returns (ok, path_or_error)."""
    try:
        os.makedirs(dest_dir, exist_ok=True)
        files = collect(homes); total = sum(f[2] for f in files) or 1
        path = os.path.join(dest_dir, name or default_name()); tmp = path + ".part"
        meta = {"format": 1, "host": socket.gethostname(), "date": int(time.time()), "homes": [os.path.basename(h.rstrip("/")) for h in homes], "files": len(files), "bytes": total}
        meta.update(extra or {})
        done = 0
        with tarfile.open(tmp, "w:gz", compresslevel=level) as tar:
            data = json.dumps(meta).encode(); ti = tarfile.TarInfo(META); ti.size = len(data); ti.mtime = int(time.time())
            import io; tar.addfile(ti, io.BytesIO(data))
            for i, (p, arc, size) in enumerate(files):
                try: tar.add(p, arcname=arc, recursive=False)
                except (OSError, tarfile.TarError): continue
                done += size
                if progress and (i % 50 == 0 or size > (8 << 20)): progress(min(99.0, 100.0 * done / total), os.path.basename(p))
        os.replace(tmp, path)
        if progress: progress(100, "")
        return True, path
    except Exception as e:
        try: os.remove(tmp)
        except Exception: pass
        return False, repr(e)

def read_meta(path):
    try:
        with tarfile.open(path, "r:gz") as tar:
            m = tar.next()
            if m and m.name == META: return json.load(tar.extractfile(m))
    except Exception: pass
    return None

def find_backups(dirs):
    """Every LMG backup directly inside the given folders, newest first: [{path, date, host, homes, bytes}]."""
    res = []
    for d in dirs:
        try: names = os.listdir(d)
        except OSError: continue
        for n in names:
            if n.startswith(PREFIX) and n.endswith(".tar.gz"):
                p = os.path.join(d, n); m = read_meta(p)
                if m: res.append({"path": p, "date": m.get("date", 0), "host": m.get("host", ""), "homes": m.get("homes", []), "bytes": m.get("bytes", 0)})
    return sorted(res, key=lambda r: -r["date"])

def safe_member(name):
    n = os.path.normpath(name)
    return not (n.startswith("/") or n.startswith("..") or "/../" in "/" + n) and any((n + "/").startswith(p) or n.startswith(p) for p in ALLOWED_RESTORE)

def restore(path, target_root="/", progress=None, homes=None):
    """Put the files of a backup back below target_root (never anything outside /home, /root and LMG settings). Existing files are replaced,
    other files stay. homes: only these home folder names. Returns (ok, count_or_error)."""
    try:
        n = 0
        with tarfile.open(path, "r:gz") as tar:
            members = [m for m in tar.getmembers() if m.name != META]
            total = max(1, len(members))
            for i, m in enumerate(members):
                if not safe_member(m.name) or m.isdev() or m.islnk() and not safe_member(m.linkname):
                    continue
                if homes is not None and m.name.startswith("home/") and m.name.split("/")[1] not in homes: continue
                tp = os.path.join(target_root, m.name)
                if os.path.lexists(tp) and not m.isdir() and (os.path.isdir(tp) and not os.path.islink(tp)): continue
                try:
                    if os.path.lexists(tp) and not m.isdir(): os.remove(tp)
                    try: tar.extract(m, target_root, set_attrs=True, numeric_owner=True, filter="tar")
                    except TypeError: tar.extract(m, target_root, set_attrs=True, numeric_owner=True)
                    n += 1
                except (OSError, tarfile.TarError):
                    continue
                if progress and i % 50 == 0: progress(100.0 * i / total, m.name)
        if progress: progress(100, "")
        return True, n
    except Exception as e:
        return False, repr(e)

def destinations():
    """Places a backup can go: mounted external drives first, then the home folder."""
    out = []
    try:
        r = subprocess.run(["lsblk", "-J", "-o", "NAME,MOUNTPOINT,RM,TRAN,LABEL,SIZE"], capture_output=True, text=True, timeout=10)
        def walk(ns):
            for n in ns or []:
                mp = n.get("mountpoint")
                if mp and (n.get("rm") in (True, "1", 1) or n.get("tran") == "usb") and mp not in ("/", "/boot", "/boot/efi"): out.append((mp, n.get("label") or n.get("name") or mp, n.get("size") or ""))
                walk(n.get("children"))
        walk(json.loads(r.stdout).get("blockdevices"))
    except Exception: pass
    return out
