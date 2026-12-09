#!/usr/bin/python3
"""Sidebar on a virtual screen: every one of the 60+ widgets can be built and updated, the panel never leaves the screen (right and left side, any width), the editor builds."""
import os, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); LMG = os.path.join(HERE, "..", "config/includes.chroot_after_packages/usr/lib/lmg")
sys.path.insert(0, LMG)
os.environ["HOME"] = tempfile.mkdtemp()
from lmgcommon import *
import sidebar_layout as SL
SL.PATH = os.path.join(os.environ["HOME"], "sb.json")
init_i18n({"language": "en"}); load_css()
import sidebar_widgets as SW, sidebar as SB
assert len(SW.REG) >= 50, len(SW.REG)
bad = []
for wid, d in SW.REG.items():
    try:
        w = d["make"](); w.update(); w.update()
        w.root.show_all()
    except Exception as e: bad.append((wid, repr(e)))
assert not bad, bad
print(len(SW.REG), "widgets build and update")
# the DEFAULT layout (what a new user gets) must fit its own width and stay on screen
_d = SL.default(); SL.save(_d, set(SW.REG), SL.PATH); _s = SB.Sidebar(); _s.show_panel(animate=False)
for _ in range(30):
    while Gtk.events_pending(): Gtk.main_iteration()
_x, _y = _s.get_position(); _w, _h = _s.get_size(); _g = Gdk.Display.get_default().get_monitor(0).get_geometry()
assert _w <= _d["width"] + 2 and _x + _w <= _g.width, "DEFAULT layout is wider than its width or off screen: %s" % ((_x, _w, _g.width),)
_s.hide_panel(); _s.destroy()
mode = sys.argv[1] if len(sys.argv) > 1 else "right"
cfg = SL.normalize({"side": mode, "width": 460, "widgets": [{"id": i, "where": "bar"} for i in SW.REG if i not in ("brightness",)][:40]}, set(SW.REG)); SL.save(cfg, set(SW.REG), SL.PATH)
sb = SB.Sidebar(); sb.show_panel(animate=False)
for _ in range(30):
    while Gtk.events_pending(): Gtk.main_iteration()
x, y = sb.get_position(); w, h = sb.get_size(); g = Gdk.Display.get_default().get_monitor(0).get_geometry()
print("side", mode, "pos", (x, y), "size", (w, h), "screen", (g.width, g.height))
assert 0 <= x and x + w <= g.width and y >= 0 and y + h <= g.height, "panel is outside the screen"
assert (x == 0) if mode == "left" else (x + w == g.width), "panel is not on its edge"
if len(sys.argv) > 2:
    Gdk.pixbuf_get_from_window(Gdk.get_default_root_window(), 0, 0, g.width, g.height).savev(sys.argv[2], "png", [], [])
sb.hide_panel()
for _ in range(60):
    while Gtk.events_pending(): Gtk.main_iteration()
    import time; time.sleep(0.01)
assert not sb.get_visible(), "the panel must be gone after hiding"
assert (sb.x_hidden() >= g.width) if mode == "right" else (sb.x_hidden() + sb.W <= 0), "hidden position must be off screen"
import sidebar_editor as ED
e = ED.Editor(); e.show_all(); print("editor ok, rows", len(e.all.get_children()))
print("sidebar ok")
