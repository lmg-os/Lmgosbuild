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
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.title_txt, self.words, self.lines, self.on_closed = title, words, lines, on_closed
        self.set_app_paintable(True); self.set_decorated(False); self.set_keep_above(True); self.set_skip_taskbar_hint(True); self.set_accept_focus(False)
        scr = self.get_screen(); vis = scr.get_rgba_visual()
        if vis is not None: self.set_visual(vis)
        # a "dock" window is put exactly where we say and never gets focus; the window manager does not decorate or move it.
        # (A POPUP + fullscreen() was ignored by xfwm4: the animation appeared small in the top-left corner.)
        self.set_type_hint(Gdk.WindowTypeHint.DOCK); self.set_resizable(False)
        disp = Gdk.Display.get_default(); mon = disp.get_primary_monitor() or disp.get_monitor(0); g = mon.get_geometry()
        bw = min(720, g.width); bh = bw * 9 // 16      # a centred panel, not the whole screen: the compositor/GPU has ~14x less to blend each frame
        self.geo = (g.x + (g.width - bw) // 2, g.y + (g.height - bh) // 2, bw, bh)
        self.set_size_request(bw, bh); self.set_default_size(bw, bh); self.move(self.geo[0], self.geo[1])
        self.surf = None; self.scale = 1.0       # drawn at most 560 px wide, then stretched: smooth even on a 4K screen
        import gc_frames; self.pl = gc_frames.Player("launch"); self.t0 = time.monotonic(); self.fade_at = None; self.tid = 0; self.closed = False
        self.connect("draw", self.on_draw); self.connect("realize", self.on_realize)

    def on_realize(self, *_):
        try: self.get_window().input_shape_combine_region(cairo.Region(), 0, 0)        # clicks go through to whatever is below
        except Exception: pass

    def start(self):
        self.show_all(); self.move(self.geo[0], self.geo[1]); self.resize(self.geo[2], self.geo[3]); self.t0 = time.monotonic(); self.tid = GLib.timeout_add(40, self.tick)

    def elapsed(self): return time.monotonic() - self.t0
    def finish(self):
        if self.fade_at is None: self.fade_at = max(self.elapsed(), gc_anim.LAUNCH_DURATION + 0.3)     # the animation is always played to its end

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
        a = self.get_allocation(); t = self.elapsed()
        if self.pl.ok():
            self.pl.paint(cr, t, a.width, a.height)
            self.text_lines(cr, a.width, a.height, t)
            if self.fade_at is not None and t > self.fade_at:
                try: self.set_opacity(max(0.0, 1 - (t - self.fade_at) / 0.4))
                except Exception: pass
            return False
        return self.live_draw(w, cr)

    def text_lines(self, cr, w, h, t):
        """what REALLY happened (from the launcher), typed in over the pre-rendered picture"""
        ls = [l for l in (self.lines or []) if l][:5]
        if not ls or t < 1.6: return
        cr.select_font_face("monospace", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); cr.set_font_size(h * 0.036)
        y = h * 0.80; shown = min(len(ls), int((t - 1.6) / 0.35) + 1)
        for l in ls[:shown]:
            cr.set_source_rgba(0.5, 0.9, 1.0, 0.95); cr.move_to(w * 0.37, y); cr.show_text(l[:44]); y += h * 0.05

    def live_draw(self, w, cr):
        cr.set_operator(cairo.OPERATOR_SOURCE); cr.set_source_rgba(0, 0, 0, 0); cr.paint(); cr.set_operator(cairo.OPERATOR_OVER)
        a = self.get_allocation(); t = self.elapsed()
        composited = self.get_screen().is_composited()
        w, h = max(1, int(a.width * self.scale)), max(1, int(a.height * self.scale))
        if self.surf is None or self.surf.get_width() != w or self.surf.get_height() != h: self.surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
        c = cairo.Context(self.surf); c.set_operator(cairo.OPERATOR_CLEAR); c.paint(); c.set_operator(cairo.OPERATOR_OVER)
        if not composited:
            fa = 1.0
            if self.fade_at is not None and t > self.fade_at: fa = max(0.0, 1 - (t - self.fade_at) / 0.45)
            c.set_source_rgba(0.0, 0.01, 0.05, fa); c.paint()
        gc_anim.draw_launch(c, w, h, t, self.title_txt, False, self.fade_at, self.words, self.lines)
        cr.save(); cr.scale(1.0 / self.scale, 1.0 / self.scale); cr.set_source_surface(self.surf, 0, 0); cr.paint(); cr.restore()
        return False


def main():
    """Runs as its own small process: the launcher stays free of GTK (about 80 MB less memory while the game is played).
    argv[1] = JSON {title, words, lines, words_end}; the launcher writes "finish" on our stdin when the game window is there. We exit when the animation is gone."""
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
