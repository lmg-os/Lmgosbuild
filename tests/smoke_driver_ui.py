#!/usr/bin/python3
"""Builds LMG Check, LMG Gaming and the welcome page with the LMG Driver card on a virtual screen, with a fake search result."""
import json, os, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "config/includes.chroot_after_packages/usr/lib/lmg")); sys.path.insert(0, os.path.join(HERE, "..", "config/includes.chroot_after_packages/usr/lib/lmg/modules"))
import driverui
d = tempfile.mkdtemp()
driverui.INFO = d + "/info.json"; driverui.STATE = d + "/state.json"
from lmgcommon import *
init_i18n({"language": "en"}); load_css()
card = driverui.DriverCard()
card.refresh()
json.dump({"checked": 1, "items": [{"id": "gaming", "cat": "gaming", "en": "Windows Gaming", "fa": "ویندوز گیمینگ", "pkgs": ["definitely-not-installed-pkg"], "size": 123456789},
                                   {"id": "wifi-8086", "cat": "firmware", "en": "Wi-Fi firmware", "fa": "وای‌فای", "pkgs": ["definitely-not-installed-pkg2"], "size": 5000000}], "total": 128456789, "error": None}, open(driverui.INFO, "w"))
card.refresh()
assert len(card.listbox.get_children()) == 2, "the found groups must be listed"
assert card.b_dl.get_visible(), "download button expected"
gcard = driverui.DriverCard("gaming"); gcard.refresh()
assert len(gcard.listbox.get_children()) == 1
assert [i["id"] for i in driverui.pending_items()] == ["gaming", "wifi-8086"]
import test as lmg_check, gaming, welcome, drivers
for mod in (lmg_check, gaming, welcome, drivers):
    p = mod.Page(None); p.show_all()
print("driver ui ok")
