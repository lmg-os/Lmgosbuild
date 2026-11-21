#!/usr/bin/python3
import os, sys, tempfile
os.environ["HOME"] = tempfile.mkdtemp()
LIB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "config/includes.chroot_after_packages/usr/lib/lmg")
sys.path.insert(0, LIB); sys.path.insert(0, os.path.join(LIB, "modules"))
import lmg_customize as C
w = C.Win()
names = [c.get_name() for c in w.stack.get_children()]
assert len(w.stack.get_children()) == 8, "pages missing"
assert not w.btn_apply.get_sensitive(), "apply must be off before any change"
w.set("accent", "green"); assert w.btn_apply.get_sensitive() and w.look["accent"] == "green"
w.take_preset("tiling"); assert w.look["tiling"] and w.look["panel_style"] == "island"
w.set("radius", 99); assert w.look["radius"] == 24
w.revert(); assert not w.btn_apply.get_sensitive()
assert C.cursor_themes()
w.drop_icon("x.desktop"); w.set("menu_bg", "#112233"); assert w.look["menu_bg"] == "#112233"
print("customize gui ok")
