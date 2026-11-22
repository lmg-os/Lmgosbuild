#!/usr/bin/python3
import os, sys, tempfile, time
os.environ["HOME"] = tempfile.mkdtemp(); os.environ.setdefault("LMG_LOG", tempfile.mkdtemp() + "/log")
LIB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "config/includes.chroot_after_packages/usr/lib/lmg")
sys.path.insert(0, LIB); sys.path.insert(0, os.path.join(LIB, "modules"))
import repair_lib as R
R.find_installs = lambda: [{"dev": "/dev/fake1", "version": "1.2", "host": "lmg-pc", "size": "40G", "new": "1.2", "newer": False}]
import lmg_repair as A
from gi.repository import GLib
for light in (False, True):
    w = A.gui(light=light, run=False)
    for _ in range(40):
        while GLib.MainContext.default().iteration(False): pass
        time.sleep(0.05)
    assert w.dev == "/dev/fake1" and w.which.get_active_id() == "/dev/fake1", "install not listed"
    w.start_job("Test", lambda pr: (pr(10, "check"), pr(50, "files", "x"), pr(100, "done"), (True, ""))[-1])
    for _ in range(60):
        while GLib.MainContext.default().iteration(False): pass
        time.sleep(0.05)
    assert w.ring.pct == 100 and w.bar.get_fraction() == 1.0 and all(l.get_text().startswith("✔") for l in w.steps.values()), "progress not shown"
    w.start_job("Fail", lambda pr: (pr(20, "open"), (False, "nope"))[-1])
    for _ in range(40):
        while GLib.MainContext.default().iteration(False): pass
        time.sleep(0.05)
    assert "nope" in w.j_result.get_label(), "failure not shown"
    w.destroy()
# Control Panel pages build
import backup, repair
print("repair gui ok")
