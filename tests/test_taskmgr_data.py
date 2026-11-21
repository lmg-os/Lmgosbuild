#!/usr/bin/env python3
import os, sys, tempfile, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "config/includes.chroot_after_packages/usr/lib/lmg"))
import taskmgr_data as T
assert T.group_name("firefox-esr", "") == "Firefox" and T.group_name("Web Content", "") == "Firefox" and T.group_name("wineserver", "") == "Windows programs (Wine)"
assert T.group_name("python3", "") == "python3" and T.group_name("", "") == "?"
assert T.uptime_text(90061) == "1:01:01" and T.rate_text(512) == "512 B/s" and T.rate_text(3 * 1024 * 1024) == "3.0 MB/s"
s = T.Sampler(); time.sleep(0.6); procs = s.sample(); time.sleep(0.6); procs = s.sample()
assert procs and all(p["pids"] and p["mem"] >= 0 for p in procs), procs[:2]
assert any(os.getpid() in p["pids"] for p in procs), "own process missing"
assert 0 <= s.cpu <= 100 and 0 <= s.mem <= 100 and len(s.history["cpu"]) == T.HIST
assert T.cpu_info()["threads"] >= 1 and T.mem_info()["total"] > 0 and isinstance(T.disks(), list)
d = tempfile.mkdtemp(); sysd = d + "/sys"; usr = d + "/usr"; os.makedirs(sysd)
open(sysd + "/a.desktop", "w").write("[Desktop Entry]\nName=Alpha\nName[fa]=آلفا\nExec=alpha\n")
open(sysd + "/b.desktop", "w").write("[Desktop Entry]\nName=Beta\nExec=beta\nHidden=true\n[Desktop Action x]\nName=No\n")
open(sysd + "/c.desktop", "w").write("[Desktop Entry]\nName=Hidden item\nNoDisplay=true\nExec=c\n")
T.AUTOSTART_DIRS = (usr, sysd)
e = {x["file"]: x for x in T.autostart_entries("fa")}
assert set(e) == {"a.desktop", "b.desktop"} and e["a.desktop"]["name"] == "آلفا" and e["a.desktop"]["enabled"] and not e["b.desktop"]["enabled"], e
T.set_autostart("a.desktop", False)
assert open(usr + "/a.desktop").read().count("Hidden=true") == 1 and open(sysd + "/a.desktop").read().count("Hidden") == 0   # /etc copy untouched
e = {x["file"]: x for x in T.autostart_entries()}; assert not e["a.desktop"]["enabled"] and e["a.desktop"]["user"]
T.set_autostart("a.desktop", True); assert T.autostart_entries()[0]["enabled"]
T.set_autostart("b.desktop", True); assert {x["file"]: x for x in T.autostart_entries()}["b.desktop"]["enabled"]
print("taskmgr data ok")
