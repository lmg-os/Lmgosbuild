#!/usr/bin/python3
"""Builds every Minesword Services page (and the package manager window) on a virtual screen: catches typos and broken widgets."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "config/includes.chroot_after_packages/usr/lib/lmg"))
import lmg_services as S
from lmgcommon import Gtk
win = S.Win()
for key, _icon, _cls in S.TOOLS:
    win.show(key)
    assert win.pages[key] is not None
print("services smoke ok:", len(S.TOOLS), "pages")
