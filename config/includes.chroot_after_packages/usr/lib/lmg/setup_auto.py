#!/usr/bin/python3
"""Unattended install for the VM test of the installer: only when the kernel command line carries
lmg-autoinstall=<base64 of the JSON settings>. Prints progress on the serial console, then switches the machine off."""
import base64, json, os, re, subprocess, sys
sys.path.insert(0, "/usr/lib/lmg")
import setup_engine as E

m = re.search(r"\blmg-autoinstall=(\S+)", open("/proc/cmdline").read())
if not m:
    sys.exit(0)


def out(s):
    for dev in ("/dev/ttyS0", "/dev/console"):
        try:
            with open(dev, "w") as f: f.write(s + "\n")
        except Exception: pass
    print(s, flush=True)


cfg = json.loads(base64.urlsafe_b64decode(m.group(1) + "=" * (-len(m.group(1)) % 4)))
out("LMG-INSTALL-START")
if cfg.get("net"):
    import setup_net, time
    base = cfg["net"].get("base_url") or setup_net.default_base()
    for i in range(60):
        if setup_net.online(base, timeout=4): out("LMG-NET-ONLINE " + base); break
        time.sleep(3)
    else: out("LMG-NET-OFFLINE " + base)
last = [-1]
def prog(p, k, t):
    if p // 10 != last[0]:
        last[0] = p // 10; out("LMG-INSTALL-PROGRESS %d %s" % (p, k))
ok, err = E.install(cfg, prog)
out("LMG-INSTALL-OK" if ok else "LMG-INSTALL-FAIL: " + err[-400:])
if not ok:
    try: out(open(E.LOG).read()[-3000:])
    except Exception: pass
subprocess.run(["systemctl", "poweroff"])
