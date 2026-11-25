#!/usr/bin/python3
"""Minesword Office window: start screen, project menu of an app, the engine download page."""
import os, sys, tempfile
os.environ["HOME"] = tempfile.mkdtemp()
LIB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "config/includes.chroot_after_packages/usr/lib/lmg/office")
sys.path.insert(0, LIB)
import gi; gi.require_version("Gtk", "3.0")
from gi.repository import Gtk
import office_core as O, office_ui
def spin():
    for _ in range(30): Gtk.main_iteration_do(False)
O.DOCS = os.path.join(os.environ["HOME"], "Docs"); O.new_project("doc", "Old one", base=O.DOCS)
h = office_ui.Hub(None); spin()
assert h.stack.get_visible_child_name() == "home"
h.show_app(O.BY_ID["doc"]); spin(); assert h.stack.get_visible_child_name() == "app"
for a in O.APPS: h.show_app(a); spin()
O.soffice = lambda: None
h2 = office_ui.Hub(("/x/a.mwdoc", "doc")); spin(); assert h2.stack.get_visible_child_name() == "install", "engine missing must show the download page"
print("office gui ok")
