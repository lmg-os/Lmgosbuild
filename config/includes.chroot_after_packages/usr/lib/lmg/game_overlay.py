"""The launch animation as a real window: full screen, see-through, click-through, drawn by gc_anim.draw_launch.
Overlay(title, words, lines).start(); overlay.finish() fades it out and closes it. Needs a running GTK main loop."""
import time
import gi
gi.require_version("Gtk", "3.0"); gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, Gdk, GLib
import cairo
import gc_anim

class Overlay(Gtk.Window):
    def __init__(self, title="GAME", words=None, lines=None, on_closed=None):
        super().__init__(type=Gtk.WindowType.POPUP)
        self.title_txt, self.words, self.lines, self.on_closed = title, words, lines, on_closed
        self.set_app_paintable(True); self.set_decorated(False); self.set_keep_above(True); self.set_skip_taskbar_hint(True); self.set_accept_focus(False)
        scr = self.get_screen(); vis = scr.get_rgba_visual()
        if vis is not None: self.set_visual(vis)
        self.fullscreen()
        self.t0 = time.monotonic(); self.fade_at = None; self.tid = 0; self.closed = False
        self.connect("draw", self.on_draw); self.connect("realize", self.on_realize)

    def on_realize(self, *_):
        try: self.get_window().input_shape_combine_region(cairo.Region(), 0, 0)        # clicks go through to whatever is below
        except Exception: pass

    def start(self):
        self.show_all(); self.t0 = time.monotonic(); self.tid = GLib.timeout_add(16, self.tick)

    def elapsed(self): return time.monotonic() - self.t0
    def finish(self):
        if self.fade_at is None: self.fade_at = self.elapsed()

    def tick(self):
        if self.closed: return False
        if self.fade_at is not None and self.elapsed() > self.fade_at + 0.45: self.close_now(); return False
        self.queue_draw(); return True

    def close_now(self):
        if self.closed: return
        self.closed = True
        if self.tid: GLib.source_remove(self.tid); self.tid = 0
        self.destroy()
        if self.on_closed: self.on_closed()

    def on_draw(self, w, cr):
        cr.set_operator(cairo.OPERATOR_SOURCE); cr.set_source_rgba(0, 0, 0, 0); cr.paint(); cr.set_operator(cairo.OPERATOR_OVER)
        a = self.get_allocation(); t = self.elapsed()
        gc_anim.draw_launch(cr, a.width, a.height, t, self.title_txt, False, self.fade_at, self.words, self.lines)
        return False
