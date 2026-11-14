#!/usr/bin/env python3
"""Cut a finished LMG OS root file system into the files the online installer downloads.

  usage: make-net-assets.py <rootfs dir> <out dir> <version>

* base parts   lmg-base-NN.tar.zst   everything except the optional layers
* layer parts  lmg-layer-<name>-NN.tar.zst   files that belong ONLY to the packages of a layer (see ci/net-layers.json)
* manifest     manifest.json  (sizes, sha256 of every part, the layers with their packages to purge when a layer is skipped)
Parts are independent tar files, ~1.3 GiB of file data each, so a broken download repeats one part, not everything.
"""
import hashlib, json, os, re, subprocess, sys

root, out, version = sys.argv[1], sys.argv[2], sys.argv[3]
here = os.path.dirname(os.path.abspath(__file__))
layers_cfg = json.load(open(os.path.join(here, "net-layers.json")))
os.makedirs(out, exist_ok=True)
PART_RAW = 1300 * 1024 * 1024
SKIP_PREFIX = ("var/lib/apt/lists/", "var/cache/apt/", "proc/", "sys/", "dev/", "run/", "tmp/")


def read_status():
    pk = {}; cur = {}
    for line in open(os.path.join(root, "var/lib/dpkg/status"), encoding="utf-8", errors="replace").read().split("\n") + [""]:
        if not line.strip():
            if cur.get("Package") and "installed" in cur.get("Status", ""):
                pk[(cur["Package"], cur.get("Architecture", ""))] = cur
            cur = {}; continue
        if line[0] in " \t": continue
        k, _, v = line.partition(":"); cur[k] = v.strip()
    return pk


pk = read_status()
print("packages:", len(pk))
names_by_arch = {}
for (n, a), c in pk.items(): names_by_arch.setdefault(n, set()).add(a)

# ---- which packages belong to which layer (and what depends on them)
layer_pk = {}
for lname, cfg in layers_cfg.items():
    sel = set()
    for (n, a), c in pk.items():
        if any(re.search(rx, n) for rx in cfg.get("name_re", [])) or a in cfg.get("foreign_arch", []):
            sel.add((n, a))
    # a package outside the layer that HARD-depends on one inside it must go with it, or purging would leave a broken system
    changed = True
    while changed:
        changed = False
        for key, c in pk.items():
            if key in sel: continue
            deps = re.split(r"[,|]", c.get("Depends", "") + "," + c.get("Pre-Depends", ""))
            dn = {re.sub(r"[\s(:].*", "", d.strip()) for d in deps if d.strip()}
            if any(n in dn for (n, a) in sel if n != key[0]):
                # only when the depended-on name is provided ONLY by the layer (an alternative or a real package elsewhere keeps it safe)
                needed = [n for (n, a) in sel if n in dn]
                if all(not any((n, a2) not in sel for a2 in names_by_arch.get(n, ())) for n in needed) and "|" not in c.get("Depends", ""):
                    sel.add(key); changed = True; print("layer %s also takes %s (depends on it)" % (lname, key[0]))
    layer_pk[lname] = sel
    print("layer", lname, len(sel), "packages")

# ---- owners of every file
info = os.path.join(root, "var/lib/dpkg/info")
owners = {}
for f in os.listdir(info):
    if not f.endswith(".list"): continue
    base = f[:-5]; n, _, a = base.partition(":")
    a = a or next(iter(names_by_arch.get(n, [""])), "")
    for line in open(os.path.join(info, f), encoding="utf-8", errors="replace"):
        p = line.strip().lstrip("/")
        if p: owners.setdefault(p, set()).add((n, a))

layer_files = {l: set() for l in layer_pk}
for p, own in owners.items():
    for l, sel in layer_pk.items():
        if own <= sel and not os.path.isdir(os.path.join(root, p)) or (own <= sel and os.path.islink(os.path.join(root, p))):
            layer_files[l].add(p); break

# ---- every entry of the tree
everything = []
for dp, dn, fn in os.walk(root, followlinks=False):
    rel = os.path.relpath(dp, root); rel = "" if rel == "." else rel
    for n in sorted(dn + fn):
        p = (rel + "/" + n) if rel else n
        if any(p + "/" == s or p.startswith(s) for s in SKIP_PREFIX): continue
        everything.append(p)
    dn.sort()
all_layer = set().union(*layer_files.values()) if layer_files else set()
base_entries = [p for p in everything if p not in all_layer]


def size_of(p):
    try:
        st = os.lstat(os.path.join(root, p)); return st.st_size if os.path.isfile(os.path.join(root, p)) and not os.path.islink(os.path.join(root, p)) else 0
    except OSError: return 0


def make_parts(prefix, entries):
    groups = []; cur = []; acc = 0
    for p in entries:
        s = size_of(p)
        if cur and acc + s > PART_RAW: groups.append(cur); cur = []; acc = 0
        cur.append(p); acc += s
    if cur: groups.append(cur)
    res = []
    for i, g in enumerate(groups, 1):
        name = "%s-%02d.tar.zst" % (prefix, i); path = os.path.join(out, name)
        lst = path + ".list"
        open(lst, "wb").write(b"\0".join(x.encode("utf-8", "surrogateescape") for x in g) + b"\0")
        raw = sum(size_of(x) for x in g)
        cmd = "tar -C %s --no-recursion --null -T %s --numeric-owner --xattrs --acls --one-file-system -cf - | zstd -19 -T0 --long=27 -q -f -o %s" % (root, lst, path)
        subprocess.run(["bash", "-c", "set -o pipefail; " + cmd], check=True)
        os.unlink(lst)
        h = hashlib.sha256(); sz = 0
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""): h.update(chunk); sz += len(chunk)
        res.append({"name": name, "size": sz, "raw": raw, "sha256": h.hexdigest(), "entries": len(g)})
        print(name, sz // 1048576, "MB (raw %d MB)" % (raw // 1048576), flush=True)
    return res


manifest = {"format": 1, "version": version, "compression": "zstd", "base": make_parts("lmg-base", base_entries), "layers": {}}
for l, cfg in layers_cfg.items():
    entries = sorted(layer_files[l])
    parts = make_parts("lmg-layer-" + l, entries) if entries else []
    manifest["layers"][l] = {"label": cfg["label"], "label_fa": cfg.get("label_fa", cfg["label"]), "desc": cfg.get("desc", ""), "desc_fa": cfg.get("desc_fa", ""),
                             "default": cfg.get("default", True), "parts": parts, "purge": sorted({n if not a or a == "amd64" or a == "all" else "%s:%s" % (n, a) for (n, a) in layer_pk[l]}),
                             "size": sum(p["size"] for p in parts), "raw": sum(p["raw"] for p in parts)}
manifest["base_size"] = sum(p["size"] for p in manifest["base"]); manifest["base_raw"] = sum(p["raw"] for p in manifest["base"])
json.dump(manifest, open(os.path.join(out, "manifest.json"), "w"), indent=1, ensure_ascii=False)
print("base %d MB; layers: %s" % (manifest["base_size"] // 1048576, {k: v["size"] // 1048576 for k, v in manifest["layers"].items()}))
