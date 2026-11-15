"""LMG OS online installer: fetch the manifest, download the parts, check their sha256, unpack them into the new system.

The manifest (manifest.json) lists the base parts and optional layers (e.g. Wine). Every part is an independent tar.zst file:
it is streamed through zstd and tar straight into the target, so nothing big is stored on the small installer image.
"""
import hashlib, json, os, subprocess, time, urllib.request
from setup_engine import run, log, InstallError

CONF = "/etc/lmg-net.json"
FALLBACK = "https://github.com/mineswordteam/lmgos_download/releases/latest/download"


def default_base():
    """Base URL: kernel command line lmg-net-base=..., else /etc/lmg-net.json, else the public release."""
    try:
        for w in open("/proc/cmdline").read().split():
            if w.startswith("lmg-net-base="): return w.split("=", 1)[1].rstrip("/")
    except OSError: pass
    try: return json.load(open(CONF)).get("base_url", FALLBACK).rstrip("/")
    except Exception: return FALLBACK


def online(base=None, timeout=6):
    try:
        urllib.request.urlopen(urllib.request.Request((base or default_base()) + "/manifest.json", method="HEAD"), timeout=timeout).close()
        return True
    except Exception as e:
        try:  # some servers refuse HEAD
            urllib.request.urlopen((base or default_base()) + "/manifest.json", timeout=timeout).close(); return True
        except Exception: log("net check: %r" % (e,)); return False


def fetch_manifest(base):
    last = None
    for i in range(3):
        try:
            with urllib.request.urlopen(base.rstrip("/") + "/manifest.json", timeout=20) as r:
                m = json.loads(r.read().decode("utf-8"))
            if m.get("format") != 1 or not m.get("base"): raise ValueError("unknown manifest format")
            return m
        except Exception as e:
            last = e; time.sleep(2)
    raise InstallError("could not read the list of files from %s (%s)" % (base, last))


def summary(m):
    """What the pages show: sizes of the base and of each optional layer (bytes)."""
    return {"version": m.get("version", ""), "base_size": m.get("base_size", 0), "base_raw": m.get("base_raw", 0),
            "layers": {k: {"label": v.get("label", k), "label_fa": v.get("label_fa", v.get("label", k)), "desc": v.get("desc", ""),
                           "desc_fa": v.get("desc_fa", ""), "default": v.get("default", True), "size": v.get("size", 0), "raw": v.get("raw", 0)}
                       for k, v in m.get("layers", {}).items()}}


def _stream(url, part, target, on_bytes):
    """Download one part, unpack it as it arrives, return the sha256 of what was received."""
    h = hashlib.sha256(); n = 0
    req = urllib.request.Request(url, headers={"User-Agent": "lmg-installer"})
    with urllib.request.urlopen(req, timeout=30) as r:
        zs = subprocess.Popen(["zstd", "-d", "-q", "--long=27", "-c"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        tar = subprocess.Popen(["tar", "-x", "-C", target, "--numeric-owner", "--xattrs", "--acls", "--same-permissions", "--overwrite", "-f", "-"],
                               stdin=zs.stdout, stderr=subprocess.PIPE)
        zs.stdout.close()
        try:
            while True:
                b = r.read(1 << 20)
                if not b: break
                h.update(b); n += len(b); zs.stdin.write(b); on_bytes(len(b))
        finally:
            try: zs.stdin.close()
            except Exception: pass
        err = tar.stderr.read().decode("utf-8", "replace"); trc = tar.wait(); zrc = zs.wait()
    if n != part["size"]: raise InstallError("%s: received %d bytes, expected %d" % (part["name"], n, part["size"]))
    if trc != 0 or zrc != 0: raise InstallError("%s: unpacking failed (%s)" % (part["name"], err.strip()[-200:]))
    return h.hexdigest()


def install_system(target, net, step, lo=10, hi=78):
    """net = {"base_url": ..., "skip": ["wine", ...]}; step(pct, key, text) reports progress."""
    base = (net.get("base_url") or default_base()).rstrip("/")
    skip = set(net.get("skip") or [])
    m = fetch_manifest(base)
    parts = list(m["base"]) + [p for k, l in m.get("layers", {}).items() if k not in skip for p in l["parts"]]
    total = sum(p["size"] for p in parts) or 1
    done = [0]
    os.makedirs(target, exist_ok=True)
    for p in parts:
        ok = False
        for attempt in range(1, 5):
            start = done[0]
            def on(nb):
                done[0] += nb
                step(lo + (hi - lo) * min(done[0], total) // total, "download", "%d / %d MB" % (done[0] >> 20, total >> 20))
            try:
                got = _stream(base + "/" + p["name"], p, target, on)
                if got != p["sha256"]: raise InstallError("%s: the file is damaged (sha256 differs)" % p["name"])
                ok = True; break
            except Exception as e:
                log("part %s attempt %d: %r" % (p["name"], attempt, e)); done[0] = start; time.sleep(3 * attempt)
        if not ok: raise InstallError("could not download %s from %s" % (p["name"], base))
    for d in ("proc", "sys", "dev", "run", "tmp", "mnt", "media"):
        os.makedirs(os.path.join(target, d), exist_ok=True)
    os.chmod(target + "/tmp", 0o1777)
    # skipped layers: their packages are still in the package database, take them out
    purge = sorted({x for k in skip for x in m.get("layers", {}).get(k, {}).get("purge", [])})
    if purge:
        step(hi, "configure", "")
        # a library that exists for amd64 and i386 has an ambiguous bare name: dpkg refuses the whole command, so name the architecture
        try:
            q = run(["dpkg-query", "--admindir=" + target + "/var/lib/dpkg", "-W", "-f", "${Package}:${Architecture}\\n"], check=False, timeout=120)
            have = set(q.stdout.split())
            purge = [x if (":" in x or (x + ":amd64") not in have) else x + ":amd64" for x in purge]
        except Exception as e:
            log("could not qualify package names: %r" % (e,))
        r = run(["dpkg", "--root=" + target, "--purge", "--force-depends", "--force-remove-reinstreq"] + purge, check=False, timeout=900)
        log("purge skipped layers rc=%s %s" % (r.returncode, (r.stdout + r.stderr)[-300:]))
        if any(":i386" in x for x in purge):
            run(["dpkg", "--root=" + target, "--remove-architecture", "i386"], check=False)
    return m
