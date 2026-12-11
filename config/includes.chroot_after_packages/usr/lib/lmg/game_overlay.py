"""The launch animation as a real window: a small "GAME BOOST" card that slides in at the top left (gc_toast), see-through and click-through.
Overlay(title, words, lines).start(); overlay.finish() lets it slide out and closes it. Needs a running GTK main loop.
(The earlier full-screen / centred versions were too heavy for a Celeron: this card is about 400x120 pixels, drawn live in a couple of milliseconds.)"""
import time
import gi
gi.require_version("Gtk", "3.0"); gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, Gdk, GLib
import cairo
import gc_toast

MARGIN = 24

def rows_from_lines(lines):
    """['> CPU PERFORMANCE MODE 4 CORES', ...] -> [('CPU', 'PERFORMANCE MODE 4...'), ...] (at most 3: what REALLY happened)"""
    out = []
    for l in (lines or []):
        parts = str(l).lstrip("> ").split(None, 1)
        if parts: out.append((parts[0][:8], (parts[1] if len(parts) > 1 else "OK")))
    return out[:3] or None

class Overlay(Gtk.Window):
    def __init__(self, title="GAME", words=None, lines=None, on_closed=None):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.title_txt, self.rows, self.on_closed = title, rows_from_lines(lines), on_closed
        self.set_app_paintable(True); self.set_decorated(False); self.set_keep_above(True); self.set_skip_taskbar_hint(True); self.set_accept_focus(False)
        scr = self.get_screen(); vis = scr.get_rgba_visual()
        if vis is not None: self.set_visual(vis)
        self.set_type_hint(Gdk.WindowTypeHint.DOCK); self.set_resizable(False)           # put exactly where we say, never focused, never decorated
        disp = Gdk.Display.get_default(); mon = disp.get_primary_monitor() or disp.get_monitor(0); g = mon.get_geometry()
        self.W, self.H = gc_toast.W + MARGIN, gc_toast.H + 8
        self.geo = (g.x, g.y + MARGIN, self.W, self.H)         # from the screen's left edge: the card slides in from there
        self.set_size_request(self.W, self.H); self.set_default_size(self.W, self.H); self.move(self.geo[0], self.geo[1])
        try:
            import look_engine; self.acc = look_engine.tint(gc_toast.ACC)
        except Exception: self.acc = gc_toast.ACC
        self.t0 = time.monotonic(); self.fade_at = None; self.tid = 0; self.closed = False
        self.connect("draw", self.on_draw); self.connect("realize", self.on_realize)

    def on_realize(self, *_):
        try: self.get_window().input_shape_combine_region(cairo.Region(), 0, 0)        # clicks go through to whatever is below
        except Exception: pass

    def start(self):
        self.show_all(); self.move(self.geo[0], self.geo[1]); self.t0 = time.monotonic(); self.tid = GLib.timeout_add(40, self.tick)

    def elapsed(self): return time.monotonic() - self.t0
    def finish(self):
        if self.fade_at is None: self.fade_at = max(self.elapsed(), gc_toast.DURATION)          # the card always plays to its end

    def tick(self):
        if self.closed: return False
        if self.elapsed() > gc_toast.DURATION + 0.2 and self.fade_at is not None: self.close_now(); return False
        self.queue_draw(); return True

    def close_now(self):
        if self.closed: return
        self.closed = True
        if self.tid: GLib.source_remove(self.tid); self.tid = 0
        self.destroy()
        if self.on_closed: self.on_closed()

    def on_draw(self, w, cr):
        cr.set_operator(cairo.OPERATOR_SOURCE); cr.set_source_rgba(0, 0, 0, 0); cr.paint(); cr.set_operator(cairo.OPERATOR_OVER)
        t = self.elapsed()
        if not self.get_screen().is_composited():        # no compositor: the corners cannot be see-through, give them the dark colour of the card
            cr.set_source_rgb(0.03, 0.05, 0.11); cr.paint()
        cr.translate(MARGIN, 4)
        gc_toast.draw(cr, gc_toast.W, gc_toast.H, min(t, gc_toast.DURATION), self.title_txt, self.rows, self.acc)
        return False

def main():
    """Runs as its own small process: the launcher stays free of GTK (about 80 MB less memory while the game is played).
    argv[1] = JSON {title, words, lines, max}; the launcher writes "finish" on our stdin when it may end. We exit when the card has slid out."""
    import json, sys
    a = json.loads(sys.argv[1])
    ov = Overlay(a.get("title", "GAME"), a.get("words"), a.get("lines"), on_closed=Gtk.main_quit)
    def on_in(fd, cond):
        line = sys.stdin.readline()
        if not line or line.strip() == "finish": ov.finish(); return False
        return True
    GLib.io_add_watch(sys.stdin.fileno(), GLib.IO_IN | GLib.IO_HUP, on_in)
    GLib.timeout_add_seconds(int(a.get("max", 40)), lambda: (ov.finish(), False)[1])        # never stay forever
    ov.start(); Gtk.main()

if __name__ == "__main__":
    main()
