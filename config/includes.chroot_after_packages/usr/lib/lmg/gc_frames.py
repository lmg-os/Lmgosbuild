"""Plays the pre-rendered Game Center animations (JPEG frames made by tools/gen_gc_frames.py).
Drawing the animation live costs 100+ ms per frame on a Celeron; a pre-rendered frame costs a few ms."""
import os
FPS = 20

def frames_dir(name):
    for d in (os.environ.get("LMG_GC_DIR", ""), "/usr/share/lmg/game-center", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "share", "lmg", "game-center")):
        p = os.path.join(d, "frames", name) if d else ""
        if p and os.path.isdir(p): return p
    return None

class Player:
    def __init__(self, name):
        self.dir = frames_dir(name); self.files = sorted(f for f in os.listdir(self.dir) if f.endswith(".jpg")) if self.dir else []
        self.idx = -1; self.pb = None
    def ok(self): return bool(self.files)
    def duration(self): return len(self.files) / float(FPS)
    def paint(self, cr, t, w, h, fit="contain"):
        """paints the frame for time t scaled to w x h (the last frame is held)"""
        import gi; gi.require_version("Gdk", "3.0"); gi.require_version("GdkPixbuf", "2.0")
        from gi.repository import Gdk, GdkPixbuf
        i = min(len(self.files) - 1, max(0, int(t * FPS)))
        if i != self.idx:
            try: self.pb = GdkPixbuf.Pixbuf.new_from_file(os.path.join(self.dir, self.files[i])); self.idx = i
            except Exception: pass
        if self.pb is None: return
        k = (max if fit == "cover" else min)(w / float(self.pb.get_width()), h / float(self.pb.get_height()))
        cr.save(); cr.translate((w - self.pb.get_width() * k) / 2, (h - self.pb.get_height() * k) / 2); cr.scale(k, k)
        Gdk.cairo_set_source_pixbuf(cr, self.pb, 0, 0)
        if k != 1.0: cr.get_source().set_filter(1)        # cairo.FILTER_FAST: cheap scaling
        cr.paint(); cr.restore()
