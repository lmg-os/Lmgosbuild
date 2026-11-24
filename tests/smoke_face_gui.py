#!/usr/bin/python3
"""Face Lock page opens (no camera, no models) and Settings hides the entry without a camera."""
import os, sys, tempfile
os.environ["HOME"] = tempfile.mkdtemp(); os.environ.setdefault("LMG_LOG", tempfile.mkdtemp() + "/log")
LIB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "config/includes.chroot_after_packages/usr/lib/lmg")
sys.path.insert(0, LIB); sys.path.insert(0, os.path.join(LIB, "modules"))
import gi; gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib
from lmgcommon import load_settings, init_i18n, load_css
init_i18n(load_settings()); load_css()
import face_ui
box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
for w in face_ui.page(): box.pack_start(w, False, False, 0)
win = Gtk.Window(); win.add(box); win.show_all()
for _ in range(20): Gtk.main_iteration_do(False)
import lmg_settings
s = lmg_settings.Win("facelock")
for _ in range(20): Gtk.main_iteration_do(False)
assert not s.btns["facelock"].get_visible(), "Face Lock must be hidden when there is no camera"
print("face gui ok")
