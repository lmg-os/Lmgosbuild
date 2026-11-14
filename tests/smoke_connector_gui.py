#!/usr/bin/python3
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "config/includes.chroot_after_packages/usr/lib/lmg"))
import lmg_connector as C
w = C.Win(); w.refresh()
q = C.QrArea(); q.set_text("http://192.168.1.5:47112/lmg-connector.apk")
assert q.matrix and len(q.matrix) >= 29, "no QR code"
assert C.pick_ip(["172.17.0.1", "192.168.1.5"]) == "192.168.1.5" and C.pick_ip([]) == ""
print("connector gui ok")
