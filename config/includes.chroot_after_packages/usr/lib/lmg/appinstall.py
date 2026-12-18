"""LMG App Installer - the logic (no GTK, so tests can run it anywhere).
kind(path) tells what a file is; the install_* functions do the parts that need no administrator:
  AppImage -> ~/Applications + a menu entry          portable archive (.tar.*, .zip) -> ~/Applications/<name> + a menu entry
  .flatpakref / .flatpak -> command for flatpak       .deb -> command for lmg-helper (administrator)        .run/.sh/.bin -> run as administrator in a terminal"""
import os, re, shutil, stat, subprocess, tarfile, zipfile

APPS = os.path.expanduser("~/Applications")
MENU = os.path.expanduser("~/.local/share/applications")
ARCH_EXT = (".tar.gz", ".tgz", ".tar.xz", ".txz", ".tar.bz2", ".tbz2", ".tar.zst", ".tar", ".zip")

def kind(path):
    n = os.path.basename(path).lower()
    if n.endswith(".deb"): return "deb"
    if n.endswith(".appimage"): return "appimage"
    if n.endswith((".flatpakref", ".flatpak")): return "flatpak"
    if n.endswith((".run", ".sh", ".bin")): return "script"
    if n.endswith(ARCH_EXT): return "archive"
    if n.endswith(".rpm"): return "rpm"
    if n.endswith(".snap"): return "snap"
    if n.endswith((".exe", ".msi")): return "windows"
    try:
        with open(path, "rb") as f: head = f.read(12)
        if head[:4] == b"\x7fELF" and os.access(path, os.X_OK): return "script"
    except OSError: pass
    return None

def nice_name(path):
    n = os.path.basename(path)
    for e in sorted(ARCH_EXT + (".appimage", ".deb", ".run", ".sh", ".bin", ".flatpakref", ".flatpak"), key=len, reverse=True):
        if n.lower().endswith(e): n = n[:-len(e)]; break
    n = re.sub(r"[-_.]?(x86[_-]64|amd64|linux|64bit|x64|i386|\d+(\.\d+)+.*)$", "", n, flags=re.I).strip("-_. ") or n
    return n.replace("_", " ").replace("-", " ").strip().title()

def _safe(name): return re.sub(r"[^A-Za-z0-9._-]+", "-", name).strip("-") or "app"

def write_menu_entry(name, exec_path, icon="application-x-executable", workdir=None):
    os.makedirs(MENU, exist_ok=True)
    f = os.path.join(MENU, "lmg-app-%s.desktop" % _safe(name).lower())
    with open(f, "w") as fh:
        fh.write("[Desktop Entry]\nType=Application\nName=%s\nExec=\"%s\"\nIcon=%s\nTerminal=false\nCategories=Utility;\n" % (name, exec_path, icon))
        if workdir: fh.write("Path=%s\n" % workdir)
    os.chmod(f, 0o755)
    return f

def install_appimage(path):
    os.makedirs(APPS, exist_ok=True)
    dst = os.path.join(APPS, os.path.basename(path))
    if os.path.abspath(dst) != os.path.abspath(path): shutil.copy2(path, dst)
    os.chmod(dst, os.stat(dst).st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return write_menu_entry(nice_name(path), dst), dst

def _is_exec_file(p):
    try:
        if not os.path.isfile(p) or os.path.islink(p): return False
        if not os.access(p, os.X_OK): return False
        with open(p, "rb") as f: h = f.read(4)
        return h == b"\x7fELF" or h[:2] == b"#!"
    except OSError: return False

def install_archive(path):
    """Unpack into ~/Applications/<name>; returns (menu entry or None, folder, main program or None)."""
    name = nice_name(path); base = os.path.join(APPS, _safe(name))
    if os.path.exists(base): shutil.rmtree(base)
    os.makedirs(base)
    if path.lower().endswith(".zip"):
        with zipfile.ZipFile(path) as z:
            for m in z.infolist():
                t = os.path.realpath(os.path.join(base, m.filename))
                if not t.startswith(os.path.realpath(base) + os.sep) and t != os.path.realpath(base): raise ValueError("unsafe path in the archive")
            z.extractall(base)
            for m in z.infolist():     # zip does not keep the executable bit
                mode = (m.external_attr >> 16) & 0o777
                if mode & 0o111:
                    try: os.chmod(os.path.join(base, m.filename), mode)
                    except OSError: pass
    elif path.lower().endswith(".tar.zst"):
        r = subprocess.run(["tar", "--zstd", "-xf", path, "-C", base, "--no-same-owner"], capture_output=True, text=True)
        if r.returncode != 0: raise ValueError(r.stderr.strip() or "could not unpack")
    else:
        with tarfile.open(path) as tf:
            for m in tf.getmembers():
                t = os.path.realpath(os.path.join(base, m.name))
                if not (t + os.sep).startswith(os.path.realpath(base) + os.sep): raise ValueError("unsafe path in the archive")
            tf.extractall(base, filter="data") if hasattr(tarfile, "data_filter") else tf.extractall(base)
    # a single top folder: use it
    top = os.listdir(base)
    root = os.path.join(base, top[0]) if len(top) == 1 and os.path.isdir(os.path.join(base, top[0])) else base
    cands = []
    for dp, dn, fn in os.walk(root):
        if dp[len(root):].count(os.sep) > 2: continue
        for f in fn:
            p = os.path.join(dp, f)
            if _is_exec_file(p) and not f.lower().startswith(("install", "uninstall", "setup", "update")) and not f.endswith((".so", ".sh")) or (f == "run.sh" and _is_exec_file(p)):
                cands.append(p)
    low = _safe(name).lower()
    cands.sort(key=lambda p: (0 if os.path.basename(p).lower().replace("-", "").replace("_", "") in (low.replace("-", ""), low.replace("-", "") + "64") else 1, p.count(os.sep), -os.path.getsize(p)))
    main = cands[0] if cands else None
    return (write_menu_entry(name, main, workdir=os.path.dirname(main)) if main else None), root, main

def flatpak_cmd(path):
    return ["flatpak", "install", "--user", "-y", "--noninteractive", path]
