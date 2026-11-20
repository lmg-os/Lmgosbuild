#!/usr/bin/python3
"""LMG Screenshot: PrtSc = whole screen, Alt+PrtSc = the window in front, Shift+PrtSc (or Win+Shift+S) = pick an area.
Saves to Pictures (or the folder chosen in LMG Settings > Screenshot), copies to the clipboard, shows a notification."""
import os, subprocess, sys, time
sys.path.insert(0, "/usr/lib/lmg")
import shotlib
import gi
gi.require_version("Gtk", "3.0"); gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, Gdk, GLib, GdkPixbuf

def grab():
    root = Gdk.get_default_root_window()
    return Gdk.pixbuf_get_from_window(root, 0, 0, root.get_width(), root.get_height()), root.get_width(), root.get_height()

def pick_region(pix):
    """Shows the frozen screen dimmed; drag to choose the area, Esc cancels. Returns (x, y, w, h) in pixels or None."""
    res = {"r": None}; st = {"a": None, "b": None}
    win = Gtk.Window(type=Gtk.WindowType.POPUP); win.set_app_paintable(True)
    sc = win.get_screen(); mon = sc.get_display().get_monitor(0)
    win.move(0, 0); win.resize(pix.get_width(), pix.get_height()); win.set_default_size(pix.get_width(), pix.get_height())
    win.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.KEY_PRESS_MASK)
    win.set_can_focus(True)
    def rect():
        if not st["a"] or not st["b"]: return None
        (x1, y1), (x2, y2) = st["a"], st["b"]; return min(x1, x2), min(y1, y2), abs(x2 - x1), abs(y2 - y1)
    def draw(w, cr):
        Gdk.cairo_set_source_pixbuf(cr, pix, 0, 0); cr.paint()
        cr.set_source_rgba(0, 0.03, 0.1, 0.55); cr.paint()
        r = rect()
        if r and r[2] > 1 and r[3] > 1:
            cr.save(); cr.rectangle(*r); cr.clip(); Gdk.cairo_set_source_pixbuf(cr, pix, 0, 0); cr.paint(); cr.restore()
            cr.set_source_rgba(0.1, 0.7, 1, 1); cr.set_line_width(2); cr.rectangle(r[0] + 1, r[1] + 1, r[2] - 2, r[3] - 2); cr.stroke()
            cr.set_source_rgba(0, 0, 0, 0.7); cr.rectangle(r[0], max(0, r[1] - 26), 110, 24); cr.fill()
            cr.set_source_rgb(1, 1, 1); cr.set_font_size(15); cr.move_to(r[0] + 6, max(17, r[1] - 8)); cr.show_text("%d x %d" % (r[2], r[3]))
        return True
    def press(w, e):
        if e.button == 1: st["a"] = st["b"] = (e.x, e.y)
        else: Gtk.main_quit()
        return True
    def motion(w, e):
        if st["a"]: st["b"] = (e.x, e.y); w.queue_draw()
        return True
    def release(w, e):
        if st["a"] and e.button == 1:
            st["b"] = (e.x, e.y); r = rect()
            if r and r[2] > 3 and r[3] > 3: res["r"] = tuple(int(v) for v in r)
            Gtk.main_quit()
        return True
    def key(w, e):
        if e.keyval == Gdk.KEY_Escape: Gtk.main_quit()
        return True
    win.connect("draw", draw); win.connect("button-press-event", press); win.connect("motion-notify-event", motion)
    win.connect("button-release-event", release); win.connect("key-press-event", key)
    win.show_all(); win.get_window().set_cursor(Gdk.Cursor.new_for_display(win.get_display(), Gdk.CursorType.CROSSHAIR))
    win.get_window().raise_(); win.get_window().focus(Gdk.CURRENT_TIME)
    seat = win.get_display().get_default_seat(); seat.grab(win.get_window(), Gdk.SeatCapabilities.ALL, True, None, None, None)
    Gtk.main(); seat.ungrab(); win.destroy()
    while Gtk.events_pending(): Gtk.main_iteration()
    return res["r"]

def notify(msg, icon=None):
    cmd = ["notify-send", "-a", "LMG Screenshot", "-t", "4000"]
    if icon: cmd += ["-i", icon]
    try: subprocess.Popen(cmd + ["LMG Screenshot", msg])
    except Exception: pass

def main():
    args = sys.argv[1:]; s = shotlib.settings()
    mode = "region" if "--region" in args else "window" if "--window" in args else "full" if "--full" in args else s["shot_mode"]
    delay = s["shot_delay"] if "--no-delay" not in args else 0
    if "--delay" in args: delay = int(args[args.index("--delay") + 1])
    if delay and mode != "region": time.sleep(delay)
    pix, W, H = grab()
    if pix is None: notify("Could not read the screen."); return 1
    if mode == "region":
        if delay: time.sleep(delay); pix, W, H = grab()
        r = pick_region(pix)
        if not r: return 0
        r = shotlib.clamp(r, W, H)
        if not r: return 0
        pix = pix.new_subpixbuf(*r)
    elif mode == "window":
        r = shotlib.active_window_rect(W, H)
        if r: pix = pix.new_subpixbuf(*r)
    folder = shotlib.target_dir(s)
    try: os.makedirs(folder, exist_ok=True)
    except Exception: pass
    if not os.access(folder, os.W_OK):
        folder = shotlib.pictures_dir(); os.makedirs(folder, exist_ok=True)
    path = shotlib.unique_path(folder, s["shot_format"])
    try:
        if s["shot_format"] == "jpg": pix.savev(path, "jpeg", ["quality"], ["92"])
        else: pix.savev(path, "png", [], [])
    except Exception as e:
        notify("Could not save: %s" % e); return 1
    if s["shot_clipboard"]:
        try: subprocess.run(["xclip", "-selection", "clipboard", "-t", "image/png" if path.endswith(".png") else "image/jpeg", "-i", path], timeout=5)
        except Exception: pass
    if s["shot_notify"]: notify(os.path.basename(path) + "\n" + os.path.dirname(path), path)
    return 0

if __name__ == "__main__":
    sys.exit(main())
