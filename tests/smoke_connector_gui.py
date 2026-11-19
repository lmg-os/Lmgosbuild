#!/usr/bin/python3
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "config/includes.chroot_after_packages/usr/lib/lmg"))
import lmg_connector as C
w = C.Win(); w.refresh()
q = C.QrArea(); q.set_text("http://192.168.1.5:47112/lmg-connector.apk")
assert q.matrix and len(q.matrix) >= 29, "no QR code"
assert C.pick_ip(["172.17.0.1", "192.168.1.5"]) == "192.168.1.5" and C.pick_ip([]) == ""
# the window is wide, not tall: even with the QR code shown it must fit a 768-high screen
w.qr.set_visible(True); w.qr_title.set_visible(True)
scroll = w.get_child(); root = scroll.get_child().get_child()
nh = root.get_preferred_height()[1]; nw = root.get_preferred_width()[1]
print("natural size", nw, "x", nh)
assert nh <= 560, "connector window is too tall: %d" % nh
assert nw <= 1100, "connector window is too wide: %d" % nw
print("connector gui ok")
