#!/usr/bin/python3
"""Integration test of lmgupdate + lmg-offline-update with fake apt/dpkg (see tests/mockbin)."""
import json, os, subprocess, sys, tempfile, shutil
HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.join(HERE, "..", "config/includes.chroot_after_packages/usr/lib/lmg")
MOCK = os.path.join(HERE, "mockbin")

def world(**flags):
    T = tempfile.mkdtemp(prefix="lmgt")
    os.makedirs(T + "/files"); os.makedirs(T + "/var"); os.makedirs(T + "/run"); os.makedirs(T + "/info")
    pk = []
    for n, old, new in (("alpha", "1.0", "1.1"), ("beta", "2.0", "2.1")):
        f = f"{T}/files/{n}.txt"; open(f, "w").write("ORIGINAL\n")
        pk.append({"name": n, "old": old, "new": new, "size": 5000, "files": [f]})
        open(f"{T}/info/{n}.list", "w").write("x\n")
    json.dump(pk, open(T + "/pk.json", "w"))
    json.dump({"alpha": "1.0", "beta": "2.0"}, open(T + "/versions.json", "w"))
    open(T + "/status", "w").write("STATUS-ORIGINAL\n")
    for k in flags:
        open(f"{T}/{k}", "w").write("1")
    return T

def env(T, **extra):
    e = dict(os.environ, T=T, LMG_VAR=T + "/var", LMG_RUN=T + "/run", LMG_LOG=T + "/log", LMG_ARCHIVES=T + "/arch",
             LMG_DPKG_STATUS=T + "/status", LMG_DPKG_INFO=T + "/info", LMG_ROOT="/", LMG_FAST="1", LMG_NO_X="1",
             LMG_PATH=MOCK + ":" + os.environ["PATH"], PATH=MOCK + ":" + os.environ["PATH"], PYTHONDONTWRITEBYTECODE="1", LMG_LIB=LIB)
    e.update(extra); return e

def py(T, code, **extra):
    return subprocess.run([sys.executable, "-c", f"import sys; sys.path.insert(0, {LIB!r}); import lmgupdate as U, json\n{code}"],
                          env=env(T, **extra), capture_output=True, text=True, timeout=120)

def offline(T, **extra):
    return subprocess.run([sys.executable, LIB + "/bin/lmg-offline-update"], env=env(T, **extra), capture_output=True, text=True, timeout=300)

def rd(p): return open(p).read()
bad = []
def check(name, cond, info=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "  " + str(info)))
    if not cond: bad.append(name)

# ---- 1. check + download + prepare + install (success)
T = world()
r = py(T, "print(json.dumps(U.check()))"); info = json.loads(r.stdout.strip().splitlines()[-1]) if r.stdout.strip() else {}
check("check finds 2 updates", info.get("count") == 2 and info.get("downloaded") is False, r.stdout + r.stderr)
check("check reports size", info.get("remaining") == 10000, info)
r = py(T, "print(U.download())"); check("download ok", r.stdout.strip().endswith("0"), r.stdout + r.stderr)
st = json.load(open(T + "/run/update-state.json")); check("state ready after download", st.get("phase") == "ready", st)
check("info downloaded true", json.load(open(T + "/var/update-info.json")).get("downloaded") is True)
r = py(T, "print(U.prepare())"); check("prepare ok", "(0, 'ok')" in r.stdout, r.stdout + r.stderr)
check("rollback archive exists", os.path.getsize(T + "/var/rollback/files.tar.gz") > 20)
os.makedirs(T + "/var", exist_ok=True)
open(T + "/var/offline-mode", "w").write("update")
r = offline(T)
res = json.load(open(T + "/var/update-result.json"))
check("success: result ok", res["ok"] is True and res["kind"] == "update", (res, r.stdout[-400:], r.stderr[-400:]))
check("success: files updated", "UPDATED" in rd(T + "/files/alpha.txt"))
check("success: versions bumped", json.load(open(T + "/versions.json")) == {"alpha": "1.1", "beta": "2.1"})
check("success: flags cleaned", not os.path.exists(T + "/var/offline-mode"))
check("success: optimize ran", "mock ldconfig" in rd(T + "/calls.log") and "mock fstrim" in rd(T + "/calls.log"), rd(T + "/calls.log"))
check("success: reboot requested", "reboot" in rd(T + "/calls.log"))
# ---- 1b. manual rollback afterwards
open(T + "/var/offline-mode", "w").write("rollback")
r = offline(T)
res = json.load(open(T + "/var/update-result.json"))
check("rollback: ok", res["ok"] is True and res["kind"] == "rollback", (res, r.stderr[-300:]))
check("rollback: files restored", rd(T + "/files/alpha.txt") == "ORIGINAL\n", rd(T + "/files/alpha.txt"))
shutil.rmtree(T)

# ---- 2. install failure -> automatic restore
T = world(); py(T, "U.check(); U.download(); print(U.prepare())")
open(T + "/var/offline-mode", "w").write("update")
r = offline(T, FAIL_INSTALL="1")
res = json.load(open(T + "/var/update-result.json"))
check("failure: result not ok", res["ok"] is False and res["kind"] == "update", res)
check("failure: restored flag", res.get("restored") is True, res)
check("failure: files restored", rd(T + "/files/alpha.txt") == "ORIGINAL\n" and rd(T + "/files/beta.txt") == "ORIGINAL\n")
check("failure: log tail present", len(res.get("log_tail", "")) > 10)
shutil.rmtree(T)

# ---- 3. verify failure (db says broken) -> restore
T = world(); py(T, "U.check(); U.download(); print(U.prepare())")
open(T + "/var/offline-mode", "w").write("update")
offline(T, FAIL_AUDIT="1")
res = json.load(open(T + "/var/update-result.json"))
check("verify failure: not ok + restored", res["ok"] is False and res.get("restored") is True, res)
shutil.rmtree(T)

# ---- 4. download failure / offline
T = world(); r = py(T, "print(U.download())", FAIL_DOWNLOAD="1")
st = json.load(open(T + "/run/update-state.json"))
check("download failure: state error", st.get("phase") == "error" and r.stdout.strip().endswith("1"), (st, r.stdout))
shutil.rmtree(T)
T = world(offline=1); r = py(T, "U.reachable = lambda *a, **k: False; print(json.dumps(U.check()))")  # the CI runner has internet, so say explicitly that Debian cannot be reached
check("offline check reports offline", '"offline"' in r.stdout, r.stdout + r.stderr)
shutil.rmtree(T)

# ---- 5. prepare refuses when not downloaded
T = world(); r = py(T, "print(U.prepare())")
check("prepare refuses without download", "(7," in r.stdout, r.stdout + r.stderr)
shutil.rmtree(T)

print("\n%d failed" % len(bad)); sys.exit(1 if bad else 0)
