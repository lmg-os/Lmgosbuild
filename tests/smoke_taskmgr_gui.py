#!/usr/bin/python3
import os, sys, time
LIB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "config/includes.chroot_after_packages/usr/lib/lmg")
sys.path.insert(0, LIB); sys.path.insert(0, os.path.join(LIB, "modules"))
import cairo
import lmg_taskmgr as M
w = M.Win()
for _ in range(3):
    time.sleep(0.4); w.sampler.sample(); w.update_processes()
assert len(w.store) > 3, "no processes listed"
assert any("python" in r[0].lower() for r in w.store), "own process missing"
w.nb.set_current_page(1); w.sampler.sample(procs=False); w.update_performance()
for k in ("cpu", "mem", "disk", "net"):
    g = w.pgraph[k]; assert g.series, k
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 400, 230); g.on_draw(g, cairo.Context(surf))
w.fill_disks(); assert w.dbox.get_children(), "no disks shown"
w.nb.set_current_page(2); w.fill_startup()
print("startup items:", len(w.sstore))
w.on_search(type("E", (), {"get_text": lambda s: "zzzz-nothing"})()); assert len(w.filt) == 0
# the Screenshot page of LMG Settings builds
import settings_more as S
assert S.page_screenshot() and "screenshot" in S.PAGES
print("taskmgr gui ok")
