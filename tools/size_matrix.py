#!/usr/bin/env python3
"""Where do the bytes of the LMG OS system go, and how small is each part once compressed (xz -9e)?
usage: size_matrix.py ROOTFS OUT.md"""
import os, sys, subprocess, fnmatch, concurrent.futures as cf
root, out = sys.argv[1], sys.argv[2]
COARSE = [
 ("wine", ["usr/lib/x86_64-linux-gnu/wine*", "usr/lib/wine*", "usr/share/wine*", "usr/lib/i386-linux-gnu/wine*", "usr/lib/x86_64-linux-gnu/libwine*", "etc/wine*"]),
 ("firmware", ["usr/lib/firmware/*", "lib/firmware/*"]),
 ("kernel modules", ["usr/lib/modules/*", "lib/modules/*"]),
 ("kernel + initrd (boot)", ["boot/*"]),
 ("firefox", ["usr/lib/firefox-esr/*", "usr/lib/firefox*"]),
 ("fonts", ["usr/share/fonts/*"]),
 ("locales and translations", ["usr/share/locale/*", "usr/share/i18n/*", "usr/lib/locale/*", "usr/share/help/*"]),
 ("docs, man, info", ["usr/share/doc/*", "usr/share/man/*", "usr/share/info/*", "usr/share/doc-base/*"]),
 ("python", ["usr/lib/python3*/*", "usr/lib/python3/*"]),
 ("icons and themes", ["usr/share/icons/*", "usr/share/themes/*", "usr/share/backgrounds/*"]),
 ("LMG apps and wallpapers", ["usr/lib/lmg/*", "usr/share/lmg/*", "usr/share/wallpapers/*"]),
 ("mesa, vulkan, llvm graphics", ["usr/lib/x86_64-linux-gnu/dri/*", "usr/lib/x86_64-linux-gnu/libLLVM*", "usr/lib/x86_64-linux-gnu/libgallium*", "usr/lib/x86_64-linux-gnu/libvulkan*", "usr/lib/x86_64-linux-gnu/libGL*"]),
 ("apt/dpkg data", ["var/lib/apt/*", "var/cache/*", "var/lib/dpkg/*"]),
 ("gstreamer, pipewire, media libs", ["usr/lib/x86_64-linux-gnu/gstreamer*/*", "usr/lib/x86_64-linux-gnu/libav*", "usr/lib/x86_64-linux-gnu/pipewire*/*"]),
]
files = []
for dp, dn, fn in os.walk(root, followlinks=False):
    for n in fn + [d for d in dn if os.path.islink(os.path.join(dp, d))]:
        p = os.path.relpath(os.path.join(dp, n), root); files.append(p)
def size(p):
    try: return os.lstat(os.path.join(root, p)).st_size
    except OSError: return 0
groups = {name: [] for name, _ in COARSE}; groups["everything else"] = []
for p in files:
    for name, pats in COARSE:
        if any(fnmatch.fnmatch(p, pat) for pat in pats): groups[name].append(p); break
    else: groups["everything else"].append(p)
def xz_size(paths):
    lf = "/tmp/sm-%d.lst" % (hash(tuple(paths[:3])) & 0xffffff)
    with open(lf, "wb") as f: f.write(b"\0".join(p.encode() for p in paths))
    r = subprocess.run("tar -C %s --null -T %s --no-recursion -cf - | xz -9e -T1 -c | wc -c" % (root, lf), shell=True, capture_output=True, text=True)
    return int(r.stdout.strip() or 0)
def job(item):
    name, paths = item; return name, len(paths), sum(size(p) for p in paths), xz_size(paths) if paths else 0
with cf.ThreadPoolExecutor(4) as ex: rows = list(ex.map(job, groups.items()))
rows.sort(key=lambda r: -r[3])
mb = lambda b: "%.0f" % (b / 1e6)
L = ["# LMG OS: where the bytes go (each part compressed alone with xz -9e)", "", "| part | files | raw MB | compressed MB |", "|---|---:|---:|---:|"]
for n, c, raw, z in rows: L.append("| %s | %d | %s | %s |" % (n, c, mb(raw), mb(z)))
L.append("| **total** | %d | %s | %s |" % (len(files), mb(sum(r[2] for r in rows)), mb(sum(r[3] for r in rows))))
# finer: top dirs of the biggest parts
def fine(title, prefix, depth):
    sub = {}
    for p in files:
        if p.startswith(prefix):
            k = "/".join(p.split("/")[:len(prefix.strip("/").split("/")) + depth]); sub.setdefault(k, []).append(p)
    items = [(k, v) for k, v in sub.items() if sum(size(p) for p in v) > 8e6]
    with cf.ThreadPoolExecutor(4) as ex: res = list(ex.map(job, items))
    res.sort(key=lambda r: -r[3]); L.extend(["", "## " + title, "", "| path | raw MB | compressed MB |", "|---|---:|---:|"])
    for n, c, raw, z in res[:30]: L.append("| %s | %s | %s |" % (n, mb(raw), mb(z)))
fine("kernel modules by folder", "usr/lib/modules/", 3)
fine("firmware by folder", "usr/lib/firmware/", 1)
fine("fonts", "usr/share/fonts/", 2)
fine("usr/share", "usr/share/", 1)
fine("usr/lib", "usr/lib/", 1)
fine("usr/lib/x86_64-linux-gnu", "usr/lib/x86_64-linux-gnu/", 1)
open(out, "w").write("\n".join(L) + "\n")
