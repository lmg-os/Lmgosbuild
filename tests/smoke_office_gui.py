#!/usr/bin/python3
"""Minesword Office window: start screen, every app's project page, opening page and the engine download page, in English and Persian.
Optional: SHOTS=dir saves screenshots of each page."""
import os, sys, tempfile
os.environ["HOME"] = tempfile.mkdtemp(); LANG = sys.argv[1] if len(sys.argv) > 1 else "en"
os.makedirs(os.environ["HOME"] + "/.config/lmg/office"); open(os.environ["HOME"] + "/.config/lmg/office/lang", "w").write(LANG)
LIB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "config/includes.chroot_after_packages/usr/lib/lmg/office")
sys.path.insert(0, LIB)
import gi; gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib
import office_core as O, office_ui
def spin(ms=700):
    end = GLib.get_monotonic_time() + ms * 1000
    while GLib.get_monotonic_time() < end: Gtk.main_iteration_do(False)
def shot(win, name):
    d = os.environ.get("SHOTS")
    if not d: return
    from gi.repository import Gdk
    w = win.get_window(); pb = Gdk.pixbuf_get_from_window(w, 0, 0, w.get_width(), w.get_height()); pb.savev("%s/%s-%s.png" % (d, LANG, name), "png", [], [])
assert office_ui.FA == (LANG == "fa")
O.DOCS = os.path.join(os.environ["HOME"], "Docs")
for k in ("doc", "sheet", "slide"): O.new_project(k, "Old " + k, base=O.DOCS)
O.new_project("doc", "گزارش سالانه ۱۴۰۵", base=O.DOCS); O.new_project("doc", "报告", base=O.DOCS)
h = office_ui.Hub(None); spin(1500)
assert h.stack.get_visible_child_name() == "home"; shot(h, "home")
for a in O.APPS: h.show_app(a); spin(1400); assert h.stack.get_visible_child_name() == "app"; shot(h, "app-" + a["id"])
h.go("home", -1); spin(300)
h.open_title.set_text("report.docx"); h.go("opening"); spin(600); shot(h, "opening")
O.soffice = lambda: None
h2 = office_ui.Hub(("/x/a.docx", "doc")); spin(800); assert h2.stack.get_visible_child_name() == "install", "engine missing must show the download page"
h2.ring.mode = "progress"; h2.ring.target = 0.42; spin(1500); shot(h2, "install")
print("office gui ok")
